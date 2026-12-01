# Ansible + Infrastructure Manager Hybrid for GEAP GitOps

Minimal sanitized reference showing Red Hat Ansible Automation Platform (AAP) or Ansible CLI orchestrating Google Cloud **Infrastructure Manager** (`config.googleapis.com`) instead of calling raw `google.cloud` modules for GEAP governance.

## Why Hybrid

- `ansible-collections/google.cloud` (`v1.16.0`) includes `gcp_vertexai_reasoning_engine` (`status: preview`, `supported_by: community`), but has **zero** native modules for Agent Gateway, Agent Registry, Model Armor, IAP Policy V2, or Cloud Run.
- Ansible does not keep a declarative state file for cloud resources.
- Delegating actuation to Infrastructure Manager keeps Terraform state, drift previews, and Day-0/Day-1 GEAP provider coverage while keeping Ansible for enterprise RBAC, approvals, and Day-2 operations.

## Playbooks

- `playbooks/preview_infra_manager.yml`: Calls `config.googleapis.com/v1` to create a non-destructive Infrastructure Manager preview for a target spoke project.
- `playbooks/apply_infra_manager.yml`: Calls `config.googleapis.com/v1` to apply a pinned Git commit SHA or Cloud Storage Terraform blueprint.
- `playbooks/verify_agent_engine.yml`: Uses `google.cloud.gcp_vertexai_reasoning_engine_info` (read-only) to verify live Agent Runtime instances after apply.

## Usage

```bash
export GCP_ACCESS_TOKEN="$(gcloud auth print-access-token)"
ansible-playbook -i inventory/hosts.yml playbooks/preview_infra_manager.yml \
  -e "mgmt_project_id=YOUR_MGMT_PROJECT" \
  -e "im_location=asia-southeast1" \
  -e "preview_id=aap-preview-001" \
  -e "git_repo=https://github.com/YOUR_ORG/geap-gitops-env.git" \
  -e "git_ref=YOUR_COMMIT_SHA" \
  -e "git_dir=projects/YOUR_SPOKE_PROJECT" \
  -e "deployer_sa=projects/YOUR_MGMT_PROJECT/serviceAccounts/gitops-deployer@YOUR_MGMT_PROJECT.iam.gserviceaccount.com"
```
