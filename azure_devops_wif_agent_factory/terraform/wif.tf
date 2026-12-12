data "google_project" "mgmt" {
  project_id = var.project_id
}

locals {
  project_number   = data.google_project.mgmt.number
  subject_parts    = split("/sc/", var.azure_devops_subject)
  subject_after_sc = length(local.subject_parts) > 1 ? local.subject_parts[1] : var.azure_devops_subject

  # Pin to Entra Object ID when provided; otherwise pin to the full Entra v2 service connection subject.
  provider_condition = (
    var.azure_devops_app_object_id != ""
    ? "assertion.oid == '${var.azure_devops_app_object_id}'"
    : "assertion.sub == '${var.azure_devops_subject}'"
  )

  wif_principal = "principal://iam.googleapis.com/projects/${local.project_number}/locations/global/workloadIdentityPools/${google_iam_workload_identity_pool.azure_devops.workload_identity_pool_id}/subject/${local.subject_after_sc}"
}

resource "google_project_service" "wif_apis" {
  for_each = var.enable_apis ? toset([
    "iam.googleapis.com",
    "iamcredentials.googleapis.com",
    "sts.googleapis.com",
  ]) : toset([])

  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

resource "google_iam_workload_identity_pool" "azure_devops" {
  project                   = var.project_id
  workload_identity_pool_id = var.workload_identity_pool_id
  display_name              = "Agent Factory Azure DevOps Pool"
  description               = "Keyless OIDC Workload Identity Pool for Azure DevOps Agent Factory pipelines."

  depends_on = [google_project_service.wif_apis]
}

resource "google_iam_workload_identity_pool_provider" "azure_devops_oidc" {
  project                            = var.project_id
  workload_identity_pool_id          = google_iam_workload_identity_pool.azure_devops.workload_identity_pool_id
  workload_identity_pool_provider_id = var.workload_identity_provider_id
  display_name                       = "Azure DevOps Entra ID v2 OIDC"
  description                        = "Maps 138-byte Entra ID v2 subject (/sc/<org>/<sc>) under GCP 127-byte google.subject limit."

  # Entra ID v2 issues a 138-byte subject; extracting after '/sc/' produces a 73-byte principal.
  attribute_mapping = {
    "google.subject" = "assertion.sub.extract('/sc/{id}')"
    "attribute.aud"  = "assertion.aud"
  }

  attribute_condition = local.provider_condition

  oidc {
    issuer_uri        = "https://login.microsoftonline.com/${var.entra_tenant_id}/v2.0"
    allowed_audiences = var.allowed_audiences
  }
}

resource "google_service_account" "deployer" {
  project      = var.project_id
  account_id   = var.deployer_sa_id
  display_name = "Agent Factory Deployer (Azure DevOps WIF)"
  description  = "Service account impersonated by Azure Pipelines for Infrastructure Manager and Artifact Registry."

  depends_on = [google_project_service.wif_apis]
}

resource "google_service_account_iam_member" "wif_impersonation" {
  service_account_id = google_service_account.deployer.name
  role               = "roles/iam.workloadIdentityUser"
  member             = local.wif_principal
}

resource "google_project_iam_member" "deployer_roles" {
  for_each = toset(var.deployer_roles)

  project = var.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.deployer.email}"
}
