# Option A: CloudFront in front of an S3 bucket (the built SPA) and one EC2 host that runs the
# same docker-compose stack as local development. Same origin for the SPA and /api, so no CORS.
module "network" {
  source = "./modules/network"
  name   = var.name
}

module "backend" {
  source        = "./modules/backend"
  name          = var.name
  vpc_id        = module.network.vpc_id
  subnet_id     = module.network.public_subnet_id
  instance_type = var.instance_type
  api_port      = var.api_port
}

module "frontend" {
  source          = "./modules/frontend"
  name            = var.name
  api_origin_host = module.backend.public_dns
  api_port        = var.api_port
}

module "ci" {
  source                 = "./modules/ci"
  name                   = var.name
  github_repo            = var.github_repo
  ecr_repository_arn     = module.backend.ecr_repository_arn
  instance_arn           = module.backend.instance_arn
  web_bucket_arn         = module.frontend.bucket_arn
  distribution_arn       = module.frontend.distribution_arn
  deploy_parameters_path = module.backend.parameters_path
}
