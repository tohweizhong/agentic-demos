# Azure DevOps Workload Identity Federation Templates for Agent Factory

Sanitized Terraform, VPC Service Controls ingress policies, and Azure Pipelines YAML templates for running a serverless Google Cloud Agent Factory (Artifact Registry + Infrastructure Manager) from Azure DevOps with zero static keys.

## Contents

- `terraform/` — Workload Identity Pool, Entra ID v2 OIDC provider (`assertion.sub.extract('/sc/{id}')` for the 127-byte `google.subject` limit), deployer Service Account, `roles/iam.workloadIdentityUser`, least-privilege project roles, and optional two-phase VPC-SC ingress policies (`vpc_sc_ingress.tf`).
- `vpc-sc/ingress_rules.yaml` — Standalone `gcloud access-context-manager perimeters update --set-ingress-policies` YAML covering Phase 1 (`iamcredentials.googleapis.com` for the WIF principal) and Phase 2 (`config.googleapis.com`, `artifactregistry.googleapis.com`, `cloudbuild.googleapis.com`, `storage.googleapis.com` for the impersonated deployer Service Account).
- `pipelines/azure-pipelines-env.yml` — Environment repository pipeline running `validate_catalog.py`, `gcloud infra-manager previews create` on PRs, and `gcloud infra-manager deployments apply` on `main`.
- `pipelines/azure-pipelines-app.yml` — Application repository pipeline running unit tests and pushing immutable `@sha256` images to Artifact Registry.

## Key Design Notes

1. **Entra ID v2 138-byte subject fix:** New Azure DevOps WIF service connections issue OIDC tokens from `https://login.microsoftonline.com/<ENTRA_TENANT_ID>/v2.0` with audience `fb60f99c-7a34-4190-8149-302f77469936` and a 138-byte `sub` (`/eid1/c/pub/t/.../sc/<org_uuid>/<sc_uuid>`). Mapping `google.subject = "assertion.sub.extract('/sc/{id}')"` keeps the GCP principal at 73 bytes (below the 127-byte limit) while `attribute_condition` pins to the full `assertion.sub` or `assertion.oid`.
2. **Two-phase VPC-SC ingress rules:** `sts.googleapis.com` `ExchangeToken` is a VPC-SC method exception. Phase 1 authorizes the WIF `principal://...` on `iamcredentials.googleapis.com` (`method = "*"`). Phase 2 authorizes the impersonated `serviceAccount:...` on Infrastructure Manager, Artifact Registry, Cloud Build, and Cloud Storage.
3. **Infrastructure Manager inside VPC-SC:** Always pass `--worker-pool` pointing to a Cloud Build private worker pool inside the same perimeter as the deployer Service Account and staging bucket.
4. **Environments without an Azure subscription:** If Entra Conditional Access blocks `AzureCLI@2`, create a manual `WorkloadIdentityFederation` service connection, keep a skipped `AzureCLI@2` step (`condition: false`) to bind authorization, and fetch the OIDC JWT via `$(System.OidcRequestUri)?api-version=7.1&serviceConnectionId=<ID>` using `Authorization: Bearer $(System.AccessToken)`.

## Quick Validation

```bash
cd terraform
terraform init -backend=false
terraform validate
terraform fmt -check
```
