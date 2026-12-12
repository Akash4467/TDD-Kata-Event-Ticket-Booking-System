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
  mock_resource "aws_cloudfront_function" {
    defaults = { arn = "arn:aws:cloudfront::123456789012:function/tickets-spa-routes" }
  }
  mock_resource "aws_cloudfront_distribution" {
    defaults = { arn = "arn:aws:cloudfront::123456789012:distribution/E123" }
  }
  mock_resource "aws_s3_bucket" {
    defaults = { arn = "arn:aws:s3:::tickets-web-123" }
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

run "backend_api_is_reachable_only_from_cloudfront" {
  command = plan
  module {
    source = "./modules/backend"
  }
  variables {
    name          = "tickets"
    vpc_id        = "vpc-123"
    subnet_id     = "subnet-123"
    instance_type = "t3.medium"
    api_port      = 8000
  }

  assert {
    condition     = length(aws_security_group.api.ingress) == 1
    error_message = "only one way in: the API port (no SSH, Session Manager is used instead)"
  }
  assert {
    condition     = one(aws_security_group.api.ingress).from_port == 8000 && one(aws_security_group.api.ingress).to_port == 8000
    error_message = "ingress must be the API port only"
  }
  assert {
    condition     = length(one(aws_security_group.api.ingress).prefix_list_ids) == 1 && contains(one(aws_security_group.api.ingress).prefix_list_ids, data.aws_ec2_managed_prefix_list.cloudfront.id)
    error_message = "ingress must come from CloudFront's origin-facing prefix list"
  }
  assert {
    condition     = length(coalesce(one(aws_security_group.api.ingress).cidr_blocks, [])) == 0
    error_message = "no CIDR ingress: the API must not be open to the internet"
  }
  assert {
    condition     = data.aws_ec2_managed_prefix_list.cloudfront.name == "com.amazonaws.global.cloudfront.origin-facing"
    error_message = "wrong prefix list"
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
    condition     = aws_ecr_repository.api.image_scanning_configuration[0].scan_on_push
    error_message = "images should be scanned on push"
  }
}

run "frontend_bucket_is_private_and_api_is_not_cached" {
  command = plan
  module {
    source = "./modules/frontend"
  }
  variables {
    name            = "tickets"
    api_origin_host = "ec2-1-2-3-4.ap-south-1.compute.amazonaws.com"
    api_port        = 8000
  }

  assert {
    condition = alltrue([
      aws_s3_bucket_public_access_block.web.block_public_acls,
      aws_s3_bucket_public_access_block.web.block_public_policy,
      aws_s3_bucket_public_access_block.web.ignore_public_acls,
      aws_s3_bucket_public_access_block.web.restrict_public_buckets,
    ])
    error_message = "the SPA bucket must not be public (CloudFront reads it through OAC)"
  }
  assert {
    condition     = aws_cloudfront_distribution.site.default_cache_behavior[0].viewer_protocol_policy == "redirect-to-https"
    error_message = "the site must be HTTPS only"
  }
  assert {
    condition     = one(aws_cloudfront_distribution.site.ordered_cache_behavior).path_pattern == "/api/*"
    error_message = "/api/* must route to the backend"
  }
  assert {
    condition     = one(aws_cloudfront_distribution.site.ordered_cache_behavior).cache_policy_id == data.aws_cloudfront_cache_policy.disabled.id
    error_message = "API responses must not be cached"
  }
  assert {
    condition     = contains(one(aws_cloudfront_distribution.site.ordered_cache_behavior).allowed_methods, "POST")
    error_message = "the API needs POST/PUT/DELETE"
  }
  assert {
    condition     = length(aws_cloudfront_distribution.site.custom_error_response) == 0
    error_message = "no distribution-wide error pages: they would turn API 404s into index.html (the SPA fallback is a viewer-request function)"
  }
}

run "ci_role_trusts_only_the_main_branch" {
  command = plan
  module {
    source = "./modules/ci"
  }
  variables {
    name                   = "tickets"
    github_repo            = "owner/repo"
    ecr_repository_arn     = "arn:aws:ecr:ap-south-1:123456789012:repository/tickets-api"
    instance_arn           = "arn:aws:ec2:ap-south-1:123456789012:instance/i-123"
    web_bucket_arn         = "arn:aws:s3:::tickets-web"
    distribution_arn       = "arn:aws:cloudfront::123456789012:distribution/E123"
    deploy_parameters_path = "/tickets"
  }

  assert {
    condition     = output.trusted_subject == "repo:owner/repo:ref:refs/heads/main"
    error_message = "only pushes to main may assume the deploy role"
  }
}
