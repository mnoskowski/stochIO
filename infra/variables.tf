variable "project_id" {
  type        = string
  nullable    = false
  description = "The GCP project ID"
}

variable "region" {
  type        = string
  description = "Default GCP region"
  default     = "europe-central2"
}

variable "image_tag" {
  type        = string
  description = "Image version tag"
  default     = "latest"
}

variable "app_secrets" {
  type        = map(string)
  description = "Map of Cloud Run env var names to Secret Manager secret IDs"
  default = {
    DATABASE_URL = "stochio-db-url"
    SECRET_KEY   = "stochio-secret-key"
  }
}

variable "cloudsql_connection_name" {
  type        = string
  description = "SQL connection name"
}

variable "github_repo" {
  type        = string
  description = "GitHub repository (owner/name) allowed to deploy via Workload Identity Federation"
  default     = "mnoskowski/stochIO"
}
