# Phase 4 — Containers, staging and redacted telemetry

Started at `5f10b8f` with the user's untracked plan preserved. The ending state is the Phase 4 milestone.

- `Dockerfile`, `.dockerignore` and `deploy/containers/` build distinct non-root API and worker images from a digest-pinned Python base. Runtime dependencies are version constrained. The worker uses CPU Torch and the checked-in model cache with a cache-only mode. The container build excludes the training examples, historical study files, plan, logs and credentials.
- `deploy/k8s/base/` provides private API and worker deployments, readiness and resource requirements, and an unprivileged runtime service account. `deploy/k8s/local/` adds PostgreSQL with a PVC, a migration job, the deterministic provider profile and a namespace deployer binding.
- `service/telemetry.py` exports OTLP only when configured. API and worker spans contain a fixed operation and outcome. No request values or automatic exception events are collected. The verifier decodes exported protobufs and scans payload and exception markers across success and failure.
- `scripts/verify_local_k8s.py` applies the overlay to a selected kind cluster, generates private fixture credentials, checks rollout and namespace access, and runs an HTTP job load. `scripts/check_staging.py` is reusable with any approved private staging endpoint.
- `.github/workflows/ci.yml` defines integration, image and resource checks. Local `actionlint` and Kubernetes server dry run passed. GitHub run success and enforced rules are separate claims.

See the [manifest and reproduction commands](evidence/phase-04/manifest.md).

## Acceptance results

| Check | Observed |
| --- | --- |
| Images | Linux arm64 API 60,241,620 bytes and worker 581,191,060 bytes by Docker inspect. Both builds and package checks passed. The worker's CPU libraries imported, and its offline packaged predictor ran without training records. |
| Database and rollout | Initial unordered apply recovered after startup retries. The ordered run waited for PostgreSQL and migration, then rolled out both deployments in 11.130 s with zero container restarts. Database readiness and migration took 20.533 s. |
| Namespace RBAC | Seven expected allow/deny decisions, including denying a different namespace, secret reads, and unrelated deployment patches. |
| Synthetic load | Six submissions and six completions on one worker. Submit-to-terminal p50 15.506 s, p95 24.642 s. The workload includes queue time. |
| OpenTelemetry | Four spans and eight metric points across success and failure. Two seeded markers, zero leaks. Local OTLP HTTP receiver. |
| CI equivalents | 19/19 tests, package checks, both builds, API server dry run and workflow lint passed locally. The GitHub branch API reported `main` unprotected and an empty active ruleset list. Required checks were not enforced at inspection. |

X (Accomplishment): Verified a containerized XAI application on local Kubernetes with scoped access and redacted telemetry.

Y (Measurement): Two deployments ready, six synthetic jobs completed, seven RBAC checks passed, and zero marker leaks across 12 exported telemetry observations. [Metrics](evidence/phase-04/metrics.json).

Z (Action): Built two images, an ordered Kubernetes staging overlay, CI checks and manual OpenTelemetry instrumentation.

CV bullet: Containerized a FastAPI and LangGraph service and verified a two-deployment Kubernetes rollout, seven namespace RBAC checks and redacted OpenTelemetry locally.

Status: Verified in kind and a local OTLP receiver. The feature revision later passed all four [GitHub Actions jobs](evidence/phase-06/github-ci.json). Cloud staging remains unverified.
