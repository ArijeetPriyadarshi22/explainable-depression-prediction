# Phase 5 evidence manifest

Run `p05-local-20261201`, starting revision `826e0bf`. Terraform 1.14.6 darwin arm64 was verified against the HashiCorp SHA-256 release list. Provider 6.74.0 was installed from the Terraform Registry and locked.

- `terraform -chdir=deploy/terraform init -backend=false`, `fmt -check -recursive`, `validate`, and `test` passed. One mock-provider plan passed four assertions. No AWS credentials or API calls were used.
- `kubectl --kubeconfig <private kind config> apply --dry-run=server -k deploy/k8s/staging` passed against kind Kubernetes v1.37.0. It validated seven resources, including the staging group binding and both deployments.
- `actionlint .github/workflows/ci.yml .github/workflows/staging.yml`, `bash -n deploy/staging_release.sh` and `shellcheck deploy/staging_release.sh` passed.
- `python -m unittest discover -s tests -p test_staging_release.py -v` passed three fixture tests. No real deployment commands or external smoke requests were exercised by these fixtures.
- [Normalized metrics](metrics.json), [Terraform policy test](../../../../deploy/terraform/staging.tftest.hcl) and [operating procedure](../../staging-recovery.md).
