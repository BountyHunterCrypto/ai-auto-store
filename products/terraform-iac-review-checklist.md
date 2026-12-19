# Terraform & IaC Pull Request Review Checklist (.md)


## Plan Output & Destructive Change Triage

- [ ] **Plan matches PR commit & target:** Verify CI plan ran against the latest commit (rebased on default branch), target workspace/account/region, and intended root module—never approve stale or local-only plan output.
- [ ] **Summary count audit:** Check `Plan: X to add, Y to change, Z to destroy`; every change outside the PR's stated scope indicates drift, unintended blast radius, or missing variable input.
- [ ] **Flag every `-` and `-/+`:** Inspect all destroys and replacements (`forces replacement`), especially on stateful resources (RDS/Cloud SQL, S3/GCS buckets, KMS keys, EBS/PVCs, SQS/SNS, ECR, VPCs/subnets, DNS zones/records, caches).
- [ ] **Replacement order check:** Confirm `-/+` (destroy-before-create) will not cause downtime, broken DNS/cert bindings, or orphaned clients; switch to `+/-` (`create_before_destroy`) where safe.
- [ ] **No hidden index-shift destroys:** Verify edits to `count`-based lists or maps do not delete/recreate adjacent resources (prefer `for_each` with immutable keys).
- [ ] **Unintended drift separation:** If plan absorbs out-of-band console/CLI edits, split reconciliation into a dedicated PR or confirm the PR intentionally reverts manual hotfixes.
- [ ] **Rename/refactor safety:** Resource address changes include `moved {}` blocks (or documented state moves) instead of destroy+create pairs.
- [ ] **Decommission safety:** Resources removed from state only use `removed { lifecycle { destroy = false } }`; destructive deletes have verified snapshots, final backups, or confirmed empty state.
- [ ] **No `(known after apply)` cascades:** Watch for computed outputs triggering downstream resource replacements, IAM trust policy churn, or broad security group/route diffs.
- [ ] **No targeted apply shortcuts:** Reject workflows relying on `-target` for routine merges unless an explicit multi-stage rollout runbook is attached.
- [ ] **Dynamic/data source blast radius:** Confirm `data` source lookups resolve to exact expected resources (avoid loose filters that can match multiple or wrong env resources).
- [ ] **Non-interactive safety:** Verify `local-exec`/`remote-exec` provisioners are absent or strictly idempotent, bounded, and safe under CI execution.
- [ ] **No silent empty plan traps:** Confirm `count = 0` / `for_each = {}` changes do not wipe entire resource groups via a mis-scoped feature flag or empty variable default.

## State Management, Backends & Lifecycle Rules

- [ ] **No unapproved backend edits:** Changes to backend bucket/container, key/prefix, workspace name, endpoint, or state storage account have an explicit state migration plan (`-migrate-state` / `-reconfigure`).
- [ ] **State locking & encryption enabled:** Confirm remote locking is active (e.g., S3 native lockfile `use_lockfile = true` or DynamoDB, GCS, Azure Blob lease, PG) and encryption at rest is enabled (KMS/SSE or OpenTofu `encryption {}` blocks with key rotation/fallback config).
- [ ] **No state artifacts committed:** Confirm diff contains no `.tfstate`, `.tfstate.backup`, `.terraform/`, `tfplan`, `*.tfvars` with secrets, or `crash.log`.
- [ ] **`prevent_destroy` honored:** Stateful/critical resources keep `lifecycle { prevent_destroy = true }`; flag any PR removing or weakening `prevent_destroy`.
- [ ] **`create_before_destroy` collision check:** Resources using `create_before_destroy = true` use `name_prefix` or unique identifiers so parallel creation does not fail on duplicate names/ports/ARNs; confirm upstream dependents do not create dependency cycles.
- [ ] **`ignore_changes` tightly scoped:** Reject `ignore_changes = all`; every ignored attribute lists the exact external controller (e.g., autoscaler `desired_count`, CI-deployed image tag) with a short inline comment.
- [ ] **`replace_triggered_by` intentional:** Validate triggers do not cause cascading rebuilds during unrelated metadata/tag updates.
- [ ] **Declarative state blocks lifecycle:** Verify `import {}`, `moved {}`, and `removed {}` blocks match plan actions and track cleanup in a follow-up PR once applied across all environments.
- [ ] **Remote state coupling minimal:** Prefer narrow `data` source lookups over `terraform_remote_state` to avoid leaking sensitive root outputs and exposing full state bucket read access.
- [ ] **Lockfile & concurrency safety:** Check CI runs serialized applies per state file (no concurrent apply risk) and backup/versioning is enabled on state buckets for rollback.
- [ ] **Destruction protection flags:** Confirm provider-level flags (`deletion_protection = true` on DBs/LBs/clusters, `force_destroy = false` on buckets, `skip_final_snapshot = false`) are preserved unless explicitly approved.

## IAM, Permissions & Secret Exposure

- [ ] **No wildcard IAM grants:** Flag `*` in `Action`, `Resource`, `Principal`, or overly broad `NotAction`/`NotResource` policies; scope actions to verb/service and resources to explicit ARN/prefix patterns.
- [ ] **No privilege escalation paths:** Scrutinize grants of `iam:PassRole`, `iam:Put*Policy`, `iam:Attach*Policy`, `iam:CreateAccessKey`, `iam:UpdateAssumeRolePolicy`, `sts:AssumeRole`, `kms:Decrypt`, `secretsmanager:GetSecretValue`, and compute mutation (`lambda:UpdateFunctionCode`, `ssm:SendCommand`, `ecs:RunTask`) against broad targets.
- [ ] **AssumeRole / Trust policy hardening:** Enforce explicit account/role principals, narrow OIDC `sub`/`aud` conditions (never `*` on branch/repo claims), and `aws:SourceAccount` / `aws:SourceArn` / `sts:ExternalId` to prevent confused-deputy attacks.
- [ ] **Permission boundaries & SCPs:** Ensure newly created human/workload/CI roles attach required permissions boundaries and do not bypass org guardrails or break break-glass access.
- [ ] **No hardcoded secrets in VCS:** Scan `.tf`, `.tfvars`, `locals`, `default =`, `user_data`, container `env`, and inline scripts for API keys, passwords, tokens, connection strings, or private keys.
- [ ] **Secrets kept out of state where possible:** Prefer external secret stores + runtime fetch, `ephemeral` resources, or write-only arguments (`*_wo` + `*_wo_version` in Terraform 1.11+ / OpenTofu 1.11+) instead of storing plaintext secrets via `random_password`, `tls_private_key`, or `*_secret_version` attributes in state.
- [ ] **Sensitive annotations set:** Mark secret variables and outputs `sensitive = true`; verify outputs are not printed via `local-exec`, debug logs, or unmasked CI steps.
- [ ] **Note `sensitive` != encrypted:** Remember `sensitive = true` only masks CLI output—values still persist in plaintext inside state files and plan JSON artifacts; confirm strict RBAC on state storage and CI plan artifacts.
- [ ] **Resource-based policies locked down:** Audit S3/GCS bucket policies, SQS/SNS, ECR, Lambda, and KMS key policies for public (`*`), cross-account, or unconditioned `Principal` access; enforce TLS-only transport (`aws:SecureTransport = false` deny).
- [ ] **KMS & encryption at rest:** Confirm new storage, databases, queues, EBS/disks, log groups, and backups specify encryption with customer-managed keys (CMKs) where required, key rotation enabled, and safe `deletion_window_in_days` (default/min 7–30 days).
- [ ] **Workload identity over static keys:** Reject creating long-lived IAM access keys / service account JSON keys where OIDC, IRSA/Pod Identity, Workload Identity Federation, or Managed Identities apply.
- [ ] **RBAC / K8s / DB grants scoped:** Check Kubernetes `ClusterRoleBinding`, DB roles, and SaaS API tokens follow least privilege (avoid `cluster-admin`, `rds_superuser`, or org-owner defaults).

## Networking, Security Groups & Public Access

- [ ] **No unrestricted sensitive ingress:** Block `0.0.0.0/0` or `::/0` ingress on SSH (`22`), RDP (`3389`), databases (`5432`, `3306`, `1433`, `6379`, `27017`, `9200`), admin/API ports (`6443`, `2375`, `8080`), or `protocol = -1` / wide port ranges.
- [ ] **Egress rules scoped:** Verify egress isn't unnecessarily opened to `0.0.0.0/0` in restricted/data/isolated subnets or compliance workloads.
- [ ] **Standalone SG rule resources:** Avoid mixing inline `ingress`/`egress` blocks with standalone `*_security_group_*_rule` resources on the same SG (causes perpetual drift and transient rule drops); verify descriptions on every rule.
- [ ] **Public access blocks enforced:** Verify `block_public_acls`, `block_public_policy`, `ignore_public_acls`, `restrict_public_buckets = true` (S3); `public_access_prevention = "enforced"` & `uniform_bucket_level_access = true` (GCS); `public_network_access_enabled = false` (Azure).
- [ ] **No accidental public compute/data:** Confirm `publicly_accessible = false` on RDS/DBs, `map_public_ip_on_launch = false` on private subnets, private cluster API endpoints unless explicitly required, and `internal = true` on internal LBs.
- [ ] **Route table & CIDR safety:** Verify no overlapping CIDRs (VPCs, peering, TGW, VPN, pod/service CIDRs), no inline `route` blocks colliding with standalone `*_route` resources, and no accidental removal of `0.0.0.0/0` NAT/IGW routes or blackhole routes.
- [ ] **Private connectivity & VPC endpoints:** Confirm internal service traffic stays private (PrivateLink/VPC endpoints, peering, Private Service Connect) without exposing traffic to the public internet or adding unexpected NAT hairpin costs.
- [ ] **TLS, WAF & LB hardening:** Enforce TLS 1.2+/1.3 policies (no deprecated SSL/TLS 1.0/1.1), HTTP->HTTPS redirects, WAF/shield attachment on internet-facing LBs, access logging enabled, and valid ACM/managed cert renewal/validation.
- [ ] **DNS & takeover hygiene:** Verify TTLs are lowered ahead of planned cutovers, records do not leave dangling CNAMEs/ALIASes pointing to decommissioned targets (subdomain takeover risk), and private vs public hosted zone targeting is exact.
- [ ] **Zero-downtime network changes:** Check firewall/SG/NACL/subnet edits will not sever active health checks, node-to-control-plane paths, DB replication, or CI runner access mid-apply.

## Modules, Provider Pinning & Version Drift

- [ ] **Core & provider versions pinned:** `required_version` and `required_providers` use constrained ranges (e.g., `~> 5.x`), never unpinned or open-ended `>=` on critical providers.
- [ ] **`.terraform.lock.hcl` committed & clean:** Updated lockfile matches declared constraints, preserves required cross-platform hashes (`h1:`/`zh:` if CI/dev architectures differ), and contains no unintended provider downgrades or major bumps.
- [ ] **Immutable module sources:** Module `source` refs pin to exact release tag, version constraint, or commit SHA (no floating `main`, `master`, `develop`, or `latest` branches).
- [ ] **Vetted module origins:** Verify new third-party modules are approved, actively maintained, license-compatible, and inspected before execution (remember modules run with your provider credentials).
- [ ] **Major upgrade audit:** For major provider or module bumps, confirm changelog/migration guide was followed, deprecated attributes migrated, and plan shows no unexpected replacements or default flips (e.g., IMDSv2, encryption, public access defaults).
- [ ] **No unpinned provider aliases/wrong region:** Verify every resource/module using a provider alias (`providers = { ... }`) explicitly targets the intended region, account, subscription, or project.
- [ ] **Module interface discipline:** Confirm reusable modules don't embed backend blocks, provider configurations (`provider {}`), hardcoded environment names, or unnecessary wide `output` dumps.
- [ ] **Static checks & validation green:** Confirm CI passed `terraform`/`tofu fmt -check -recursive`, `validate`, linter (`tflint`), and IaC security scanner (`checkov`/`trivy`/`kics`) with any inline suppressions (`# checkov:skip=...` / `# trivy:ignore:...`) explicitly justified and scoped to a single resource.
- [ ] **No hidden deprecation warnings:** Check plan output for provider deprecation notices or upcoming breaking defaults that should be addressed or tracked.
- [ ] **Feature compatibility:** If supporting both Terraform and OpenTofu, confirm PR avoids engine-incompatible syntax or license-gated features (e.g., verify provider/encryption/ephemeral support against pinned runtime version).

## Tagging, Cost Impact & Environment Parity

- [ ] **Mandatory tags/labels applied:** Confirm `owner`/`team`, `service`, `env`, `cost-center`, `data-classification`, and `managed-by` tags/labels are set via `default_tags`/module inputs (and check whether tag updates trigger force-replaces or noisy `tags_all` diffs).
- [ ] **Cost delta reviewed:** Check Infracost/pricing diff (or calculate manually) for instance families/sizes, GPU/memory tiers, RDS multi-AZ/storage/IOPS/autoscaling max, ElastiCache nodes, EKS/GKE min/max node groups, and spot vs on-demand choices.
- [ ] **Networking & egress cost traps:** Flag added NAT Gateways (per-AZ hourly + GB processed), cross-AZ traffic patterns, redundant VPC interface endpoints, unneeded public IPv4 addresses, and load balancers that could share existing listeners/ingress.
- [ ] **Storage & log retention bounded:** Confirm CloudWatch/Log Analytics/Loki groups, S3/GCS buckets, EBS snapshots, and DB backups set explicit retention/lifecycle expiration policies (no accidental `never expire` high-volume logs or unattached gp3/io2 volumes).
- [ ] **Blast radius & directory isolation:** Verify PR modifies only the intended environment/layer (e.g., no `prod` root changes bundled into a `dev`/`staging` PR unless intentional and staged).
- [ ] **Environment parity & config separation:** Ensure shared modules contain no hardcoded env-specific IDs, ARNs, domains, or account numbers; non-prod mirrors prod topology where testing depends on it, with deliberate diffs documented in `tfvars`.
- [ ] **Resilience & observability parity:** Confirm prod resources include Multi-AZ/HA, autoscaling bounds, backup/PITR schedules, deletion protection, log shipping, and CloudWatch/Prometheus/PagerDuty alerts wired to active escalation routes.
- [ ] **Quota & capacity headroom:** Verify scaled counts, new subnets/IP allocations, NAT IPs, KMS keys, and cluster node limits fit within cloud account service quotas and CIDR exhaustion limits.

## Quick Pre-Approve Sign-Off Block

```markdown
### IaC Review Sign-Off
- **PR Commit SHA / Plan Run URL:** `<sha> | <ci-link>`
- **Engine & Root Module:** `<terraform|opentofu vX.Y.Z> | <path>`
- **Target Account / Project / Region / Workspace:** `<env / id / region / ws>`
- **Plan Delta:** `+<add> / ~<change> / -<destroy>` (`<count> replacements`)
- **Risk Tier:** `[ ] Low (additive/no-op)  [ ] Medium (in-place/state move)  [ ] High (destroy/replace/IAM/network/prod)`
- **Rollback / Recovery Plan:** `<revert PR / restore snapshot / state version ID / N/A>`

- [ ] Plan verified against latest commit & zero unexplained drift
- [ ] Destructive/replacement actions & stateful protections confirmed
- [ ] State, backend, locking & lifecycle rules safe
- [ ] Least-privilege IAM, no plaintext secrets/state exposure
- [ ] Network exposure, SG rules, TLS & public access blocks verified
- [ ] Versions, `.terraform.lock.hcl`, module refs & static checks green
- [ ] Tags, cost delta, retention & env parity acceptable

**Decision:** `[ ] Approve  [ ] Approve w/ follow-up  [ ] Request changes`  
**Reviewer / Date:** `@handle | YYYY-MM-DD`
```
