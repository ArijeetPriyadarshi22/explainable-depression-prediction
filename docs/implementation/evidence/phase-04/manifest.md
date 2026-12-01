# Phase 4 evidence manifest

Run `p04-local-20261201` on macOS 26.7.3 arm64, Docker 29.10.1 in a dedicated Colima profile, kind 0.33.0 and Kubernetes v1.37.0, using Python 3.11.14 images and PostgreSQL 17.12. Starting revision `5f10b8f`. The staging namespace used synthetic inputs and a local SDK fixture, with no paid model generations.

```sh
docker build --target api -t xai-api:local .
docker build --target worker -t xai-worker:local .
kind create cluster --name xai-stage --wait 120s
kind load docker-image xai-api:local xai-worker:local --name xai-stage
python scripts/verify_local_k8s.py --context kind-xai-stage
python -m scripts.verify_telemetry
actionlint .github/workflows/ci.yml
```

- [Local Kubernetes result](kubernetes.json) records duration from apply to migration and readiness, image sizes, namespace access checks, and six-job load timings.
- [OpenTelemetry result](telemetry.json) records decoded OTLP protobuf spans and metric points after actual HTTP exports. Both API and worker operations exercised normal and forced-error outcomes. Export payloads stay local. The staging cluster's exporter is optional and its in-cluster export was not measured.
- [Normalized metrics](metrics.json) link observations to their run mode and denominator.
- [Workflow](../../../../.github/workflows/ci.yml) defines integration, image and Kubernetes validation jobs. Local commands exercise those categories. Remote workflow outcomes and required branch rules require separate evidence.
- The released feature revision later passed four of four [GitHub Actions jobs](../phase-06/github-ci.json). Branch enforcement was checked independently.
