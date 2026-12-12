variable "project_id" {
  type        = string
  description = "Google Cloud management project ID hosting the WIF pool and deployer service account."
}

variable "enable_apis" {
  type        = bool
  default     = false
  description = "Whether Terraform enables IAM, IAM Credentials, and STS APIs on project_id."
}

variable "workload_identity_pool_id" {
  type        = string
  default     = "agent-factory-azure-pool"
  description = "ID of the Workload Identity Pool (4-32 lowercase letters, digits, or hyphens)."
}

variable "workload_identity_provider_id" {
  type        = string
  default     = "azure-devops-oidc"
  description = "ID of the OIDC Workload Identity Provider inside the pool."
}

variable "entra_tenant_id" {
  type        = string
  description = "Microsoft Entra ID tenant UUID issuing Azure DevOps Workload Identity Federation tokens."
}

variable "allowed_audiences" {
  type        = list(string)
  default     = ["fb60f99c-7a34-4190-8149-302f77469936"]
  description = "Allowed OIDC token audiences. Default is the Entra ID v2 Azure Token Exchange App ID."
}

variable "azure_devops_subject" {
  type        = string
  description = "Full Entra ID v2 subject string from Azure DevOps service connection details (for example /eid1/c/pub/t/.../sc/<org_id>/<sc_id>)."
}

variable "azure_devops_app_object_id" {
  type        = string
  default     = ""
  description = "Optional Microsoft Entra Object ID (oid) of the Azure DevOps service principal. If set, pins attribute_condition to assertion.oid."
}

variable "deployer_sa_id" {
  type        = string
  default     = "agent-factory-deployer"
  description = "Account ID of the Google Cloud deployer service account impersonated by Azure Pipelines."
}

variable "deployer_roles" {
  type = list(string)
  default = [
    "roles/config.agent",
    "roles/artifactregistry.writer",
    "roles/logging.logWriter",
    "roles/storage.objectAdmin",
  ]
  description = "Least-privilege IAM roles granted to the deployer service account on project_id."
}

variable "target_spoke_project_numbers" {
  type        = list(string)
  default     = []
  description = "Target spoke project numbers allowed in Phase 2 VPC-SC ingress rules (defaults to project_id's number when empty)."
}

variable "enable_vpc_sc_ingress" {
  type        = bool
  default     = false
  description = "Set true to manage two-phase VPC Service Controls ingress policies for WIF and the deployer service account."
}

variable "vpc_sc_access_policy_id" {
  type        = string
  default     = ""
  description = "Organization Access Context Manager policy ID (required when enable_vpc_sc_ingress is true)."
}

variable "vpc_sc_perimeter_name" {
  type        = string
  default     = ""
  description = "VPC Service Controls perimeter short name (required when enable_vpc_sc_ingress is true)."
}

variable "vpc_sc_source_access_level" {
  type        = string
  default     = "*"
  description = "Access Level resource name (accessPolicies/<id>/accessLevels/<name>) for Azure DevOps runner IPs, or '*' for Microsoft-hosted agents."
}
