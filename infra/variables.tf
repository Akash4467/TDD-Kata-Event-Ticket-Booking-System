variable "name" {
  description = "Prefix for every resource name."
  type        = string
  default     = "tickets"
}

variable "environment" {
  type = string
}

variable "region" {
  type = string
}

variable "github_repo" {
  description = "owner/name of the GitHub repository whose main branch may deploy."
  type        = string
}

variable "instance_type" {
  description = "Runs the API, Postgres, Redis and Elasticsearch together, so it needs about 4 GB of RAM."
  type        = string
  default     = "t3.medium"
}

variable "api_port" {
  type    = number
  default = 8000
}
