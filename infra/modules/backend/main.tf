# The API host: one EC2 instance running the docker-compose stack (FastAPI, Postgres, Redis,
# Elasticsearch), its image repository, and its secrets in SSM Parameter Store.
variable "name" {
  type = string
}

variable "vpc_id" {
  type = string
}

variable "subnet_id" {
  type = string
}

variable "instance_type" {
  type = string
}

variable "api_port" {
  type = number
}

variable "volume_size_gb" {
  type    = number
  default = 30
}

locals {
  parameters_path = "/${var.name}"
}

data "aws_region" "current" {}
data "aws_caller_identity" "current" {}

# --- Image repository -------------------------------------------------------------------------

resource "aws_ecr_repository" "api" {
  name                 = "${var.name}-api"
  image_tag_mutability = "MUTABLE" # `latest` moves on each deploy; every image also gets its commit SHA
  force_delete         = true      # demo stack: `tofu destroy` should not trip over old images
  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecr_lifecycle_policy" "api" {
  repository = aws_ecr_repository.api.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "keep the last 10 images"
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 10 }
      action       = { type = "expire" }
    }]
  })
}

# --- Secrets ----------------------------------------------------------------------------------
# Generated here, so they never sit in the repo. They are also in the (encrypted, private) state.

resource "random_password" "jwt_secret" {
  length  = 48
  special = false
}

resource "random_password" "postgres" {
  length  = 32
  special = false # it goes into a connection URL
}

resource "aws_ssm_parameter" "jwt_secret" {
  name  = "${local.parameters_path}/jwt_secret"
  type  = "SecureString"
  value = random_password.jwt_secret.result
}

resource "aws_ssm_parameter" "postgres_password" {
  name  = "${local.parameters_path}/postgres_password"
  type  = "SecureString"
  value = random_password.postgres.result
}

# --- Network access ---------------------------------------------------------------------------

data "aws_ec2_managed_prefix_list" "cloudfront" {
  name = "com.amazonaws.global.cloudfront.origin-facing"
}

resource "aws_security_group" "api" {
  name        = "${var.name}-api"
  description = "API port from CloudFront only; no SSH (Session Manager instead)"
  vpc_id      = var.vpc_id

  ingress {
    description     = "API from CloudFront"
    from_port       = var.api_port
    to_port         = var.api_port
    protocol        = "tcp"
    prefix_list_ids = [data.aws_ec2_managed_prefix_list.cloudfront.id]
  }

  egress {
    description = "image pulls, package updates, SSM"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

# --- Instance role ----------------------------------------------------------------------------

data "aws_iam_policy_document" "ec2_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "api" {
  name               = "${var.name}-api-host"
  assume_role_policy = data.aws_iam_policy_document.ec2_trust.json
}

resource "aws_iam_role_policy_attachment" "ssm_core" {
  role       = aws_iam_role.api.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore" # Session Manager + Run Command
}

resource "aws_iam_role_policy_attachment" "ecr_read" {
  role       = aws_iam_role.api.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonEC2ContainerRegistryReadOnly"
}

data "aws_iam_policy_document" "read_parameters" {
  statement {
    actions   = ["ssm:GetParameter", "ssm:GetParameters", "ssm:GetParametersByPath"]
    resources = ["arn:aws:ssm:${data.aws_region.current.region}:${data.aws_caller_identity.current.account_id}:parameter${local.parameters_path}/*"]
  }
}

resource "aws_iam_role_policy" "read_parameters" {
  name   = "read-app-parameters"
  role   = aws_iam_role.api.id
  policy = data.aws_iam_policy_document.read_parameters.json
}

resource "aws_iam_instance_profile" "api" {
  name = "${var.name}-api-host"
  role = aws_iam_role.api.name
}

# --- Instance ---------------------------------------------------------------------------------

data "aws_ssm_parameter" "al2023" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

resource "aws_instance" "api" {
  ami                    = data.aws_ssm_parameter.al2023.value
  instance_type          = var.instance_type
  subnet_id              = var.subnet_id
  vpc_security_group_ids = [aws_security_group.api.id]
  iam_instance_profile   = aws_iam_instance_profile.api.name
  user_data              = file("${path.module}/user_data.sh")

  metadata_options {
    http_tokens                 = "required" # IMDSv2 only
    http_put_response_hop_limit = 2          # containers may need instance credentials
  }

  root_block_device {
    volume_type = "gp3"
    volume_size = var.volume_size_gb
    encrypted   = true
  }

  tags = { Name = "${var.name}-api" }

  lifecycle {
    # A newer AMI or edited bootstrap script must not replace the host (and its data) on apply.
    ignore_changes = [ami, user_data]
  }
}

resource "aws_eip" "api" {
  domain   = "vpc"
  instance = aws_instance.api.id
  tags     = { Name = "${var.name}-api" }
}

output "public_dns" {
  value = aws_eip.api.public_dns
}

output "instance_id" {
  value = aws_instance.api.id
}

output "instance_arn" {
  value = aws_instance.api.arn
}

output "ecr_repository_url" {
  value = aws_ecr_repository.api.repository_url
}

output "ecr_repository_arn" {
  value = aws_ecr_repository.api.arn
}

output "parameters_path" {
  value = local.parameters_path
}
