# AWS staging deployment and recovery

## Approved prerequisites

Use an existing EKS cluster and a PostgreSQL target in an explicitly approved AWS account, region and budget. Record the approved account, target, private network path, access owner and spend ceiling in the staging change record. Use synthetic data throughout. The module configures ECR and release identity against those resources. PostgreSQL, the cluster and the account's existing GitHub OIDC identity provider are prerequisites.

Run work in a disposable local environment first:

```sh
terraform -chdir=deploy/terraform init -backend=false
terraform -chdir=deploy/terraform fmt -check -recursive
terraform -chdir=deploy/terraform validate
terraform -chdir=deploy/terraform test
kubectl kustomize deploy/k8s/staging
bash -n deploy/staging_release.sh
python -m unittest discover -s tests -p test_staging_release.py -v
```

For an approved AWS plan, supply the specific inputs via a private variable file and configure a protected, locking backend outside this local-validation checkout. Confirm the AWS identity and exact EKS cluster for the approved role. Review the plan before any apply. The AWS provider only accepts the configured account. Preserve the plan, state and assumed-role evidence in protected storage.

## First release

1. A cluster administrator bootstraps the `xai-stage` namespace, Role, RoleBinding, private service, and two deployments from `deploy/k8s/staging`. Render the overlay to a temporary file with approved initial ECR digests in place of the two unconfigured image references. Confirm the EKS cluster supports API access entries, and assign pull access to the workload's approved node role.
2. Install API and worker secrets from approved secret storage. The API needs `xai-api-secrets` keys `database-url` and `api-tokens`. The worker needs `xai-worker-secrets` keys `database-url` and, for live calls, `google-api-key`. Run `python -m service.worker --migrate` using the worker image and scoped migration credentials inside the approved network before opening the service to requests. Use private PostgreSQL connections and TLS for the staging API. Supply optional `xai-observability/otlp-endpoint` only for an approved private collector.
3. Configure the GitHub environment `staging` with review requirements and a `main` branch rule. Set `AWS_REGION`, `AWS_ACCOUNT_ID`, `EKS_CLUSTER`, `ECR_REPOSITORY`, `AWS_STAGING_ROLE_ARN`, `XAI_STAGING_RUNNER` and `XAI_SMOKE_URL` using the approved environment. Set the environment secret `XAI_SMOKE_TOKEN` to a synthetic-owner credential. The runner needs private network access, Docker, AWS CLI and kubectl. Use an ephemeral isolated runner when available.
4. Trigger the manual workflow on a reviewed `main` revision. It reruns CI before requesting the staging environment, gets short-lived OIDC credentials, publishes immutable images and updates the two deployments by digest. The smoke uses the private HTTPS endpoint. Record the CI run, image digests, rollout and smoke counts. Confirm the AWS deploy identity can patch only the two named Deployments in the namespace and is denied secret reads and access outside the namespace.

## Rollback and recovery drills

The release script records the previous two digests before mutating deployments. If a rollout or smoke fails, it restores both previous digests and waits for readiness. When a job is interrupted before the trap or rollback fails, use the protected record of last-known-good digests. With an approved release identity and context, set both images back by digest and run the two rollout commands and synthetic smoke. Preserve the service and worker revisions as one release.

For an approved worker restart drill, record the starting timestamp immediately before terminating one worker while synthetic jobs are in flight. Record the accepted job count, per-job terminal state and job attempts. The worker's advisory lock is released when its database session closes. A replacement claims interrupted work with its existing thread ID and deadline and may repeat an unfinished node. End measurement when both deployment readiness and the target job completions recover. Count accepted work lacking a terminal outcome as lost or unresolved explicitly. For rollback, measure from the image restoration request through both deployment readiness checks and the post-rollback smoke.

For database restoration, use an approved separate disposable target and backup. Measure from restore initiation to verified checkpoint access plus a synthetic job submission and terminal result. Report jobs restored, missing accepted jobs, restore time, recovery attempts and cost. Keep production credentials and participant data out of drills. Use only a scrubbed result summary for the implementation evidence index.
