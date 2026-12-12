output "wif_pool_name" {
  description = "Full resource name of the Workload Identity Pool."
  value       = google_iam_workload_identity_pool.azure_devops.name
}

output "wif_provider_name" {
  description = "Full resource name of the Azure DevOps OIDC provider."
  value       = google_iam_workload_identity_pool_provider.azure_devops_oidc.name
}

output "wif_audience" {
  description = "Audience URI used in the external_account ADC credential JSON."
  value       = "//iam.googleapis.com/${google_iam_workload_identity_pool_provider.azure_devops_oidc.name}"
}

output "wif_principal" {
  description = "Exact Google Cloud IAM principal string granted workloadIdentityUser."
  value       = local.wif_principal
}

output "deployer_service_account_email" {
  description = "Email of the impersonated deployer service account."
  value       = google_service_account.deployer.email
}

output "external_account_adc_template" {
  description = "Sanitized external_account credential JSON template (populate credential_source.file at pipeline runtime)."
  value = jsonencode({
    type                              = "external_account"
    audience                          = "//iam.googleapis.com/${google_iam_workload_identity_pool_provider.azure_devops_oidc.name}"
    subject_token_type                = "urn:ietf:params:oauth:token-type:jwt"
    token_url                         = "https://sts.googleapis.com/v1/token"
    service_account_impersonation_url = "https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/${google_service_account.deployer.email}:generateAccessToken"
    credential_source = {
      file = "/path/to/azure_oidc.jwt"
      format = {
        type = "text"
      }
    }
  })
}
