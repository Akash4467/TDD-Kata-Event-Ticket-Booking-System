# The deploy workflow reads these (as GitHub repository variables, see README).
output "site_url" {
  value = "https://${module.frontend.domain_name}"
}

output "region" {
  value = var.region
}

output "deploy_role_arn" {
  value = module.ci.role_arn
}

output "ecr_repository_url" {
  value = module.backend.ecr_repository_url
}

output "instance_id" {
  value = module.backend.instance_id
}

output "web_bucket" {
  value = module.frontend.bucket_name
}

output "distribution_id" {
  value = module.frontend.distribution_id
}

output "parameters_path" {
  value = module.backend.parameters_path
}
