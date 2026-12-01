# Phase 0 — Baseline and study provenance

The local checkout matched the requested repository by its existing SSH origin. The starting revision was `691cde1565df281f93b6f512621e77254bb9cd9c` on `main`, with 172 tracked files, no tracked edits, and an untracked user-supplied plan. No ancestor or repository AGENTS.md applied. The ending state is the Phase 0 milestone on `feat/depression-xai-engineering`. The user-supplied plan remains local.

| Requirement | Status | Current source and evidence |
| --- | --- | --- |
| Python prototype, four MCP tools and bounded ReAct | Verified | [Server](../../architecture/mcp_modular_agent/mcp_server.py), [controller](../../architecture/mcp_modular_agent/agent_controller.py), [contracts](../../tests/test_mcp_modular_agent.py), [actual SDK plus Gemini](evidence/phase-00/live.json). Three routing decisions exclude prediction and the optional post-loop SHAP fallback. |
| Codex guidance and reusable skills | Missing | No project guidance or skill discovered in the inventory. Phase 1. |
| Historical study and model comparison | Partial | [Analysis entry point](../../analysis/run_analysis.py) and [reported condition totals](../../analysis/tables/phase2_task1_system_counts.csv) exist. Approved final input lineage is unconfirmed. |
| FastAPI, durable PostgreSQL and bounded execution | Missing | [Original dependencies](../../requirements.txt) and current tracked inventory. The controller cap applies to routing only. Phase 2. |
| Specialists, verifier and paired comparison | Missing | [Original client](../../architecture/mcp_modular_agent/mcp_client.py) has one routing controller. [Offline baseline](evidence/phase-00/deterministic.json) precedes coordinator work. Phase 3. |
| Containers, Kubernetes, CI, telemetry and AWS recovery | Missing | None of the target infrastructure paths were tracked. Phases 4 and 5. |

## Implementation and reproduction

- `analysis/study_counts.py` accepts explicit final CSV paths and emits only four-column rating, participant and condition aggregates. It includes all records in the approved final extracts and flags bad ratings or unknown conditions.
- `benchmarks/cases.py` defines 40 deterministic cases and three separate synthetic live fixtures. `benchmarks/run.py` exercises the existing fallback controller, serialized fixture tools and a stub generator, with ambiguous routes, multiple tools and repeated tool failure.
- `benchmarks/live.py` instruments real SDK tool attempts. `benchmarks/live_provider.py` shares a pre-send token ledger with the MCP subprocess so the counterfactual call consumes the same budget as planning and generation. `tests/test_live_budget.py` verifies exact rendered input, exhaustion, missing counts and failed-attempt accounting.
- `venv/bin/python -m unittest discover -s tests -v` passed 12 of 12 baseline tests and then 15 of 15 after the budget guards. `venv/bin/python scripts/run_simple_model_demo.py` completed. It warned that the preexisting estimator was saved with scikit-learn 1.8.0 and loaded with 1.9.1. `venv/bin/python test_pipeline.py --help` completed. The standalone aggregate command passed synthetic checks for missing, invalid and valid ratings in both schemas. Full commands and versions are in the [manifest](evidence/phase-00/manifest.md).

| Mode | Workload | Result |
| --- | --- | --- |
| Deterministic fallback, fixture tools | 40 cases | 34 first routes allowed, 39 completions, 101 tool attempts, 40 fallback cases, 0.038 ms p50, 0.639 ms p95. |
| Real stdio and live Gemini | Three cases | SHAP 25.580 s, RAG 14.743 s and counterfactual 43.568 s. All three first tool attempts matched the routing rubric. Two completed. |
| Live budget and usage | 11 attempted generations | 7,343 of 8,000 reserved tokens. Ten responses reported 4,872 input and 827 output tokens. Thoughts were omitted. The failed transport attempt has no usage, so observed tokens are a partial total and cost is unavailable. No case stopped at the shared budget. |
| Minimum evidence check | Four returned evidence groups | One literal span match. The check is conservative and does not measure claim-level entailment. |

The counterfactual case first hit a planner transport failure and used the original deterministic route fallback. The SDK server ran the counterfactual tool and the controller requested a second evidence tool. The final generator reached the output cap. The run rejected the truncated response, preserving the partial case in the report. Gemini used zero paid warm-ups. MentaLLaMA was blocked for the production loader because its configured `/scratch/apriyadar/huggingface` cache is absent. A separate local cache contains roughly 25 GiB of weights and the host has 8 GiB of RAM. No alternate offloaded profile was exercised.

## Study provenance

Reported Phase 1 totals are 263 evaluations across 16 participants, with 70 SHAP, 66 counterfactual, 64 RAG and 63 hybrid. Reported Phase 2 totals are 107 evaluations across 14 participants, with 53 Agentic XAI and 54 MentaLLaMA. The plan reports 1,480 valid item scores. The approved final exports were unavailable. Repository logs and existing row-level outputs may include sensitive study material, so they were neither reproduced nor copied into evidence. No combined unique-participant count or comparative advantage was established. [Phase 1 condition artifact](../../analysis/tables/phase1_task1_explanation_counts.csv), [Phase 2 condition artifact](../../analysis/tables/phase2_task1_system_counts.csv).

## CV candidate

X (Accomplishment): Verified the routing and tool boundary of a modular XAI prototype.
Y (Measurement): Four SDK-discovered tools, 34 of 40 allowed first routes with deterministic fallback and three of three on a single live Gemini pass. Two of three live cases completed. [Metrics](evidence/phase-00/metrics.json).
Z (Action): Built a deterministic benchmark and bounded live harness around the existing stdio MCP service.
CV bullet: Benchmarked a four-tool Python MCP explanation agent on 40 synthetic scenarios and verified correct first-tool routing on all three budgeted Gemini smoke cases.
Status: Verified for the stated local and live synthetic workloads.
