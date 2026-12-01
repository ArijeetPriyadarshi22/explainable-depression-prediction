# Phase 5 — Staging release and recovery preparation

Started at `826e0bf` with the user's untracked plan preserved. The ending state is the Phase 5 milestone.

- `deploy/terraform/` defines immutable ECR images, a short-lived deploy role tied to this repository's staging environment, a repo-scoped ECR permission policy and an EKS access entry for one group. It reuses an existing approved cluster, PostgreSQL service and account OIDC provider. The provider restricts AWS requests to the configured account.
- `deploy/k8s/staging/` binds that group to the namespace role. Runtime service accounts have no API token. Deployment changes are scoped to the named API and worker resources.
- `.github/workflows/staging.yml` requires a successful CI run and the staging environment on a manual `main` release. It publishes immutable per-run tags with OIDC, resolves exact digests, and clears temporary CLI configuration.
- `deploy/staging_release.sh` validates the target and digests, reads both previous digests, waits for rollout and runs a two-job smoke. It restores both previous images if the rollout or smoke fails. Tests assert successful rollout commands, rollback commands and rejection before mutation of an invalid digest. Workflow lint caught a job-scope context issue that was corrected. The release guard was made explicit after the invalid-digest test exposed a Bash version difference.
- [Staging recovery runbook](staging-recovery.md) defines approval scope, bootstrap, smoke, and recovery measurement, including pre-approved disposable database restoration.

## Acceptance and open checks

Terraform formatting, provider initialization, validation and one mock plan passed. The mock plan asserted immutable tags, exact OIDC subject and audience, and the staging group. Seven rendered resources passed schema and admission validation in the local kind server. Three mocked release tests passed. See the [manifest](evidence/phase-05/manifest.md).

AWS plans against a real account, provisioning and rollout are blocked pending approval of the account, staging target and budget. Live access checks, CI environment protection, image digests from ECR, staging smoke, rollback drills, checkpoint recovery under AWS load, database restoration, and cost are unmeasured. The mocked rollback test supports the command behavior only.

X (Accomplishment): Prepared a scoped AWS staging release and rollback workflow.

Y (Measurement): One local mock-provider Terraform plan with four assertions, seven Kubernetes manifest objects validated, and three release-script cases passed. [Metrics](evidence/phase-05/metrics.json).

Z (Action): Authored ECR, OIDC and EKS access configuration, digest-based deployment and rollback, and a recovery runbook.

CV bullet: Prepared a Terraform and GitHub Actions staging pipeline with scoped OIDC, digest-pinned releases and rollback, validated with a mock Terraform plan and three release-script tests.

Status: Verified for local configuration and test scope. AWS outcomes remain blocked.
