provider "google" {
  project = var.project_id
  region  = var.region
}

resource "google_project_service" "apis" {
  for_each = toset([
    "run.googleapis.com",
    "artifactregistry.googleapis.com",
    "secretmanager.googleapis.com",
    "iam.googleapis.com",
    "iamcredentials.googleapis.com",
    "sts.googleapis.com",
    "sqladmin.googleapis.com"
  ])
  service            = each.key
  disable_on_destroy = false
}

resource "google_secret_manager_secret" "secrets" {
  for_each   = var.app_secrets
  secret_id  = each.value
  depends_on = [google_project_service.apis]

  replication {
    auto {}
  }
}

resource "google_artifact_registry_repository" "repo" {
  location      = var.region
  repository_id = "stochio-repo"
  format        = "DOCKER"
  depends_on    = [google_project_service.apis]

  cleanup_policy_dry_run = false

  cleanup_policies {
    id     = "purge-excess"
    action = "DELETE"
    condition { tag_state = "ANY" }
  }

  cleanup_policies {
    id     = "retain-latest"
    action = "KEEP"
    most_recent_versions { keep_count = 5 }
  }
}

resource "google_service_account" "cloudrun_runtime" {
  account_id   = "stochio-runtime"
  display_name = "Cloud Run Runtime SA"
  description  = "Dedicated Identity for stochIO Cloud Run service"
  depends_on   = [google_project_service.apis]
}

resource "google_secret_manager_secret_iam_member" "runtime_secret_accessor" {
  for_each  = google_secret_manager_secret.secrets
  secret_id = each.value.secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.cloudrun_runtime.email}"
}
resource "google_project_iam_member" "runtime_roles" {
  for_each = toset([
    "roles/cloudsql.client"
  ])
  project = var.project_id
  role    = each.key
  member  = "serviceAccount:${google_service_account.cloudrun_runtime.email}"

}
resource "google_service_account" "cicd_deployer" {
  account_id   = "stochio-deployer"
  display_name = "CI/CD deployer SA"
  depends_on   = [google_project_service.apis]
}

resource "google_project_iam_member" "deployer_roles" {
  for_each = toset([
    "roles/artifactregistry.writer",
    "roles/run.developer"
  ])
  project = var.project_id
  role    = each.key
  member  = "serviceAccount:${google_service_account.cicd_deployer.email}"
}

resource "google_service_account_iam_member" "deployer_act_as_runtime" {
  service_account_id = google_service_account.cloudrun_runtime.name
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${google_service_account.cicd_deployer.email}"
}



resource "google_cloud_run_v2_service" "app" {
  name                = "stochio"
  location            = var.region
  deletion_protection = false # false in dev
  depends_on = [
    google_project_service.apis,
    google_service_account.cloudrun_runtime,
    google_project_iam_member.runtime_roles,
    google_secret_manager_secret_iam_member.runtime_secret_accessor
  ]

  template {
    service_account = google_service_account.cloudrun_runtime.email
    volumes {
      name = "cloudsql"
      cloud_sql_instance {
        instances = [var.cloudsql_connection_name]
      }
    }
    containers {
      image = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.repo.repository_id}/stochio:${var.image_tag}"
      volume_mounts {
        mount_path = "/cloudsql"
        name       = "cloudsql"
      }
      env {
        name  = "AUTH_COOKIE_SECURE"
        value = "true"
      }
      dynamic "env" {
        for_each = google_secret_manager_secret.secrets
        content {
          name = env.key
          value_source {
            secret_key_ref {
              secret  = env.value.secret_id
              version = "latest"
            }
          }
        }

      }
      ports {
        container_port = 8000
      }
      startup_probe {
        http_get {
          path = "/health"
          port = 8000
        }
        timeout_seconds   = 5
        failure_threshold = 5
      }

    }
    scaling {
      min_instance_count = 0
      max_instance_count = 2
    }
  }

  lifecycle {
    ignore_changes = [
      template[0].containers[0].image,
      client,
      client_version
    ]
  }
}

resource "google_cloud_run_v2_service_iam_member" "public_access" {
  location = google_cloud_run_v2_service.app.location
  name     = google_cloud_run_v2_service.app.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}

output "service_url" {
  value = google_cloud_run_v2_service.app.uri
}

output "repository_url" {
  value = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.repo.repository_id}"
}
