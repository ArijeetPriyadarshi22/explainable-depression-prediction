# Phase 6 — Release verification and CV handoff

Starting revision `4581608` was the completed AWS preparation milestone. The user-supplied plan remained an untracked local file. The ending state is the release audit milestone on the feature branch.

- [Architecture and operations](operations.md) describes the two entry-point families, persistence and cancellation semantics, configuration and reproducible benchmark commands. [Staging recovery](staging-recovery.md) covers the protected rollout and rollback path. The root README links to both without changing its historical entry points.
- The [claim-to-evidence index](index.md) links all six claim families to the phase reports and distinguishes the local, live and historical results. The comparative and deployment outcomes below are scoped to their observed workloads.

## Final release checks

| Check | Result and scope |
| --- | --- |
| Regression and entry points | 22/22 tests passed on Python 3.11.9, zero skips. Pip metadata, CLI help and the predictor demo passed. The original CLI use case 5 exercised real stdio MCP and SHAP with a stub provider. Telegram testing was outside the requested scope. |
| Local service | Six of six fixture jobs completed across two workers. Submit-to-terminal p50 4.329 s and p95 4.754 s. One interrupted job resumed in 3.789 s. One in-flight cancellation reached terminal in 230 ms. The multi-agent HTTP path returned an evidence ID. This run overlapped other local release checks, so it is unfit for a latency comparison. |
| Staging and telemetry | The Phase 4 clean kind rollout measured two ready deployments, six completed jobs, seven RBAC checks and zero marker leaks across 12 OTLP observations. The final kind rerun rolled out the rebuilt images in 11.288 s with zero restarts. All six jobs and seven RBAC checks passed again. [Final kind result](evidence/phase-06/kubernetes.json). |
| Deployment code | Both workflow files passed actionlint. Terraform validation and its one mocked plan passed. The final image build and package checks use pinned base and dependency inputs. |
| GitHub Actions | All four jobs passed at source revision `0c6a83f`, covering integration, two image targets and Kubernetes manifests. Required branch checks were not enforced at inspection. [CI run](https://github.com/ArijeetPriyadarshi22/explainable-depression-prediction/actions/runs/46749428251). |
| Phase 0 live | Two of three completed with three correct first routes. 11 attempts, 7,343 reserved tokens, 4,872 input and 827 output tokens from 10 responses. One attempt lacks usage. |
| Phase 3 paired live | One complete pair, one partial and one budget-stopped. Eight attempts, 5,454 reserved tokens, 2,816 input and 602 output tokens from six responses. Two attempts lack usage. |

The later packaging, HTTP telemetry and deployment work preserved the paid benchmark's model, prompts, tool calls and local cache behavior. The final audit reuses the recorded paid runs. See the [reproduction manifest](evidence/phase-06/manifest.md), [release metrics](evidence/phase-06/metrics.json), [Phase 0 live smoke](evidence/phase-00/live.json), and [Phase 3 live comparison](evidence/phase-03/paired-live.json).

Approved final study exports and a usable configured MentaLLaMA runtime were unavailable. Study counts remain reported. The AWS deployment and recovery claims still require an approved account, target and budget. A small or partial live sample cannot establish quality, performance or cost improvement. GitHub CI checks and enforcement are tracked separately from local results.

## Ranked CV shortlist

### 1. Durable service

X (Accomplishment): Verified a checkpointed asynchronous service.

Y (Measurement): One interrupted local job resumed without repeating prediction. Six concurrent jobs completed across two workers in the final integration. [Service acceptance](phase-02.md#acceptance-results), [final local service run](evidence/phase-06/service-run.json).

Z (Action): Built the FastAPI endpoints, LangGraph orchestration and PostgreSQL queue with durable budgets and cancellation.

CV bullet: Built a FastAPI and LangGraph explanation service that resumed an interrupted job from PostgreSQL checkpoints in a local integration test without repeating prediction.

Status: Verified locally with PostgreSQL and real fixture SDK transport.

### 2. Specialist agent comparison

X (Accomplishment): Implemented and compared an evidence-verifying specialist workflow.

Y (Measurement): Forty-three deterministic paired cases in the same graph, with 42 completions per controller, and one complete and one partial live pair. [Paired benchmark](phase-03.md).

Z (Action): Built the coordinator, SHAP, RAG and counterfactual specialists, evidence IDs and verifier alongside the original controller.

CV bullet: Built a coordinator with three MCP-backed explanation specialists and an evidence verifier, then benchmarked it against the original controller on 43 paired synthetic cases.

Status: Verified for the deterministic workload, with partial live corroboration.

### 3. Local Kubernetes and observability

X (Accomplishment): Verified an instrumented and containerized service.

Y (Measurement): Two deployments ready, seven RBAC checks matched and zero seeded marker leaks across 12 OTLP observations. [Local staging](phase-04.md#acceptance-results).

Z (Action): Built two container targets, Kubernetes manifests, a scoped deployment role, and redacted metrics and tracing.

CV bullet: Containerized a FastAPI and LangGraph service and verified a two-deployment Kubernetes rollout, seven namespace RBAC checks and redacted OpenTelemetry locally.

Status: Verified in kind and a local OTLP receiver.

Additional candidates cover the [MCP prototype](phase-00.md#cv-candidate), [Codex workflow](phase-01.md), and [AWS configuration preparation](phase-05.md#acceptance-and-open-checks). The study and AWS recovery items still need independent verification before stronger claims can be used.
