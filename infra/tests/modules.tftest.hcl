# Plan-only checks of each module against a mock AWS provider: no credentials, no cost.
#   cd infra && tofu init -backend=false && tofu test
mock_provider "aws" {
  mock_data "aws_iam_policy_document" {
    defaults = { json = "{}" }
  }
  mock_data "aws_ssm_parameter" {
    defaults = { value = "ami-0123456789abcdef0" }
  }
  mock_data "aws_region" {
    defaults = { region = "ap-south-1" }
  }
  mock_data "aws_availability_zones" {
    defaults = { names = ["ap-south-1a"] }
  }
  mock_data "aws_caller_identity" {
    defaults = { account_id = "123456789012" }
  }
  mock_resource "aws_eip" {
    defaults = { public_ip = "13.233.10.20" }
  }
}
mock_provider "random" {}

run "network_has_one_public_subnet_with_internet_route" {
  command = plan
  module {
    source = "./modules/network"
  }
  variables {
    name = "tickets"
  }

  assert {
    condition     = one(aws_route_table.public.route).cidr_block == "0.0.0.0/0"
    error_message = "the public route table must send traffic to the internet gateway"
  }
  assert {
    condition     = aws_subnet.public.map_public_ip_on_launch == false
    error_message = "the host gets a fixed Elastic IP, not a random public IP"
  }
}

run "backend_exposes_only_http_and_https" {
  command = apply # apply against the mock, so the Elastic IP (and the site address) are known
  module {
    source = "./modules/backend"
  }
  variables {
    name          = "tickets"
    vpc_id        = "vpc-123"
    subnet_id     = "subnet-123"
    instance_type = "c7i-flex.large"
  }

  assert {
    condition     = join(",", sort([for rule in aws_security_group.api.ingress : tostring(rule.from_port)])) == "443,80"
    error_message = "only HTTP (certificate challenge + redirect) and HTTPS may come in: no API port, no SSH"
  }
  assert {
    condition     = alltrue([for rule in aws_security_group.api.ingress : rule.from_port == rule.to_port])
    error_message = "ingress rules must be single ports, not ranges"
  }
  assert {
    condition     = output.site_host == "13-233-10-20.sslip.io"
    error_message = "the site address is the Elastic IP as an sslip.io name, so Caddy can get a certificate"
  }
  assert {
    condition     = aws_instance.api.metadata_options[0].http_tokens == "required"
    error_message = "the instance must require IMDSv2"
  }
  assert {
    condition     = aws_instance.api.root_block_device[0].encrypted
    error_message = "the data volume (Postgres, Elasticsearch) must be encrypted"
  }
  assert {
    condition     = aws_ssm_parameter.jwt_secret.type == "SecureString" && aws_ssm_parameter.postgres_password.type == "SecureString"
    error_message = "secrets must be SecureString parameters"
  }
  assert {
    condition     = aws_ecr_repository.api.image_scanning_configuration[0].scan_on_push && aws_ecr_repository.web.image_scanning_configuration[0].scan_on_push
    error_message = "images should be scanned on push"
  }
}

run "ci_role_trusts_only_the_main_branch" {
  command = plan
  module {
    source = "./modules/ci"
  }
  variables {
    name                = "tickets"
    github_repo         = "owner/repo"
    github_repo_ids     = "owner@1/repo@2"
    ecr_repository_arns = ["arn:aws:ecr:ap-south-1:123456789012:repository/tickets-api"]
    instance_arn        = "arn:aws:ec2:ap-south-1:123456789012:instance/i-123"
  }

  assert {
    condition     = output.trusted_subjects == ["repo:owner/repo:ref:refs/heads/main", "repo:owner@1/repo@2:ref:refs/heads/main"]
    error_message = "only main may assume the deploy role, by name or by GitHub's immutable owner@id/repo@id subject"
  }
  assert {
    condition     = aws_iam_openid_connect_provider.github.url == "https://token.actions.githubusercontent.com" && aws_iam_openid_connect_provider.github.client_id_list == toset(["sts.amazonaws.com"])
    error_message = "the stack must create GitHub's OIDC provider (a fresh account has none)"
  }
}
