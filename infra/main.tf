# One EC2 host running the docker-compose stack. Caddy on it serves the SPA and proxies /api on a
# single HTTPS address (same origin, so no CORS). CloudFront was the plan; see README for why not.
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
}

module "ci" {
  source              = "./modules/ci"
  name                = var.name
  github_repo         = var.github_repo
  github_repo_ids     = var.github_repo_ids
  ecr_repository_arns = [module.backend.ecr_repository_arn, module.backend.web_repository_arn]
  instance_arn        = module.backend.instance_arn
}
