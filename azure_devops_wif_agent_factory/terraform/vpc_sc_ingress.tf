locals {
  perimeter_id = (
    var.enable_vpc_sc_ingress
    ? "accessPolicies/${var.vpc_sc_access_policy_id}/servicePerimeters/${var.vpc_sc_perimeter_name}"
    : ""
  )

  phase2_target_projects = (
    length(var.target_spoke_project_numbers) > 0
    ? [for n in distinct(concat([local.project_number], var.target_spoke_project_numbers)) : "projects/${n}"]
    : ["projects/${local.project_number}"]
  )
}

# Phase 1: Allow the Azure DevOps WIF principal to call iamcredentials.googleapis.com
# (GenerateAccessToken) to impersonate the deployer service account.
# sts.googleapis.com ExchangeToken is a VPC-SC method exception and does not need an ingress rule.
resource "google_access_context_manager_service_perimeter_ingress_policy" "azdo_wif_impersonation" {
  count     = var.enable_vpc_sc_ingress ? 1 : 0
  perimeter = local.perimeter_id

  ingress_from {
    identities = [local.wif_principal]
    sources {
      access_level = var.vpc_sc_source_access_level
    }
  }

  ingress_to {
    resources = ["projects/${local.project_number}"]
    operations {
      service_name = "iamcredentials.googleapis.com"
      method_selectors {
        # iamcredentials.googleapis.com requires wildcard method selection in VPC-SC.
        method = "*"
      }
    }
  }
}

# Phase 2: Once impersonated, downstream calls carry the GCP Service Account identity.
# Allow the deployer SA to invoke Infrastructure Manager, Artifact Registry, Cloud Build, and GCS.
# Note: Infrastructure Manager inside VPC-SC also requires a Cloud Build private worker pool
# residing inside the same perimeter as the deployer SA and GCS staging bucket.
resource "google_access_context_manager_service_perimeter_ingress_policy" "azdo_deployer_apis" {
  count     = var.enable_vpc_sc_ingress ? 1 : 0
  perimeter = local.perimeter_id

  ingress_from {
    identities = ["serviceAccount:${google_service_account.deployer.email}"]
    sources {
      access_level = var.vpc_sc_source_access_level
    }
  }

  ingress_to {
    resources = local.phase2_target_projects

    operations {
      service_name = "config.googleapis.com"
      method_selectors {
        method = "*"
      }
    }

    operations {
      service_name = "artifactregistry.googleapis.com"
      method_selectors {
        method = "*"
      }
    }

    operations {
      service_name = "cloudbuild.googleapis.com"
      method_selectors {
        method = "*"
      }
    }

    operations {
      service_name = "storage.googleapis.com"
      method_selectors {
        method = "*"
      }
    }
  }
}
