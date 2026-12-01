# Phase 6 evidence manifest

Run `p06-local-20261201` on macOS 26.7.3 arm64, Python 3.11.9, PostgreSQL 17.12, Kubernetes v1.37.0, Docker 29.10.1 and Terraform 1.14.6. Started from implementation revision `4581608`.

- `python -m unittest discover -s tests -v`, `python -m pip check`, `python test_pipeline.py --help` and `python scripts/run_simple_model_demo.py` passed. A separate CLI run used `--uc 5 --text` with synthetic text, the real stdio server and a patched deterministic planner and generator.
- `python scripts/verify_service.py --verify-multi`, against an empty disposable local PostgreSQL database, produced [final service evidence](service-run.json).
- `python -m scripts.verify_telemetry` produced [final OTLP evidence](telemetry.json).
- `actionlint .github/workflows/ci.yml .github/workflows/staging.yml`, `shellcheck deploy/staging_release.sh`, `terraform fmt -check -recursive`, `terraform validate`, `terraform test` and Kubernetes server dry-run for the AWS overlay passed locally.
- `docker build --target api -t xai-api:local .` and the matching worker command rebuild the release artifacts. [Image IDs and sizes](images.json) were captured locally. The worker model smoke passes a synthetic string with networking disabled.
- The rebuilt images were loaded into kind and deployed in a fresh disposable namespace. `python scripts/verify_local_k8s.py --context kind-xai-stage` produced [final rollout evidence](kubernetes.json).
- Phase 0 and Phase 3 live evidence remains tied to the reports and is reused. No fresh paid calls occurred in this phase.
- [Normalized metrics](metrics.json), [release review](../../phase-06.md), and [implementation index](../../index.md).
- GitHub Actions reported four successful jobs for source revision `0c6a83f`. The [sanitized job summary](github-ci.json) supports the remote result. Subsequent commits contain only evidence and prose.
