# The deploy workflow reads these (as GitHub repository variables, see README).
output "site_url" {
  value = "https://${module.backend.site_host}"
}

output "site_host" {
  value = module.backend.site_host
}

output "region" {
  value = var.region
}

output "deploy_role_arn" {
  value = module.ci.role_arn
}

output "api_repository_url" {
  value = module.backend.ecr_repository_url
}

output "web_repository_url" {
  value = module.backend.web_repository_url
}

output "instance_id" {
  value = module.backend.instance_id
}

output "parameters_path" {
  value = module.backend.parameters_path
}
