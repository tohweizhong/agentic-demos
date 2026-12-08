terraform {
  required_version = ">= 1.6.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
  }
}

variable "project_id" {
  type        = string
  description = "Target Google Cloud project ID"
}

variable "region" {
  type    = string
  default = "asia-southeast1"
}

variable "kms_key_id" {
  type        = string
  description = "Cloud KMS key resource ID for CMEK encryption"
}

# INTENTIONAL VIOLATION SEC-01: Open SSH from 0.0.0.0/0
resource "google_compute_firewall" "yard_telemetry_ssh" {
  name    = "cymbal-port-telemetry-ssh"
  network = "default"
  project = var.project_id

  allow {
    protocol = "tcp"
    ports    = ["22"]
  }

  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["yard-telemetry"]
}

# INTENTIONAL VIOLATIONS SEC-02 and SEC-03: Missing CMEK, missing public_access_prevention
resource "google_storage_bucket" "yard_telemetry_raw" {
  name                        = "${var.project_id}-yard-telemetry-raw"
  location                    = "ASIA-SOUTHEAST1"
  project                     = var.project_id
  uniform_bucket_level_access = false
}

# INTENTIONAL VIOLATION SEC-02: Public read binding on operational bucket
resource "google_storage_bucket_iam_member" "yard_telemetry_public_read" {
  bucket = google_storage_bucket.yard_telemetry_raw.name
  role   = "roles/storage.objectViewer"
  member = "allUsers"
}

# INTENTIONAL VIOLATION SEC-04: Unpinned :latest container image
resource "google_cloud_run_v2_service" "berth_telemetry_api" {
  name     = "cymbal-berth-telemetry-api"
  location = var.region
  project  = var.project_id

  template {
    containers {
      image = "asia-southeast1-docker.pkg.dev/cymbal-port-registry/telemetry/berth-api:latest"
    }
  }
}
