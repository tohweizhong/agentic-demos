# Cymbal Port Cloud Security Baseline

All infrastructure changes in port telemetry projects must pass these four mandatory rules before deployment:

1. **Rule SEC-01 (No public SSH or database ingress):** Firewall rules must never allow `0.0.0.0/0` on SSH (port `22`) or database ports (`5432`, `3306`). Restrict SSH to Identity-Aware Proxy (`35.235.240.0/20`).
2. **Rule SEC-02 (No public Cloud Storage access):** Cloud Storage buckets must never grant `allUsers` or `allAuthenticatedUsers` IAM bindings, and must enforce `uniform_bucket_level_access = true` plus `public_access_prevention = "enforced"`.
3. **Rule SEC-03 (Customer-Managed Encryption Keys):** Operational telemetry buckets must specify an explicit `encryption { default_kms_key_name = var.kms_key_id }` block.
4. **Rule SEC-04 (Pinned immutable container digests):** Cloud Run service container images must pin an immutable `@sha256:...` digest and must never deploy `:latest` tags.
