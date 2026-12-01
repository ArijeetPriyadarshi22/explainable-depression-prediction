# Phase 3 — Coordinator, specialists and verifier

Started at `607e50c` with the user's untracked plan preserved. The ending state is the Phase 3 milestone.

- `service/agents.py` adds deterministic routing, typed specialist claims, stable evidence IDs and an exact-match verifier. It accepts known claims, replaces unsupported text in one deterministic repair, and abstains when a tool produced no supportable claim. A counterfactual is only stated as a label change when the candidate actually flipped the model's label.
- `service/api.py`, `service/store.py`, `service/graph.py` and `service/compute.py` support an optional `controller: "multi"` request field. Historical job payloads and callers use `single`. Both controllers use the same validated graph, allowlisted tools and final model generator. The coordinator and verifier require no generation. The original controller and legacy CLI/Telegram entry points are retained.
- `benchmarks/paired.py` uses identical synthetic questions and tools on both sides. Decisions and tool attempts share limits. The live budget guard accounts for route, counterfactual and final generation, and skips a pair if the remaining budget cannot even reserve its minimum.
- `tests/test_specialists.py` tests the allowlist, one-time repair, evidence IDs and counterfactual abstention. `scripts/verify_service.py --verify-multi` tests the selectable controller in the real service with a fixture provider.

## Deterministic paired evidence

| Metric | Single | Multi |
| --- | ---: | ---: |
| Allowed first route | 37/43 | 43/43 |
| Complete | 42/43 | 42/43 |
| Abstained | 0/43 | 0/43 |
| Exact evidence claims | 42/84 | 60/60 |
| Tool attempts | 104 | 104 |
| Work attempts | 240 | 243 |
| p50 | 2.468 ms | 2.542 ms |
| p95 | 3.663 ms | 3.715 ms |

Both sides correctly routed all three held-out cases offline. The shared failure fixture failed on both sides. These timings cover an in-memory graph and deterministic tool stubs. The scorer matches exact, approved tool-derived sentences. The fixture injects an unsupported sentence to measure behavior the verifier was designed to handle. The score is a structural regression measure. It does not evaluate arbitrary paraphrases or clinical explanation quality. No independent scorer was available. See the [paired fixture run](evidence/phase-03/paired-offline.json).

## Live paired smoke

| Synthetic case | Single | Multi |
| --- | --- | --- |
| SHAP | Completed in 14.196 s. 3 model attempts, 1,303 input and 236 output tokens, 0/7 exact-format evidence matches. | Completed in 6.703 s. 1 model attempt, 444 input and 156 output tokens, 2/2 exact-format evidence matches after repair. |
| RAG | Partial in 41.490 s. 3 attempts, one response reporting 360 input and 42 output tokens. Transport failure and HTTP 503 left two attempts without usage. | Completed in 11.635 s. 1 model attempt, 709 input and 168 output tokens, 3/3 exact-format evidence matches after repair. |
| Counterfactual | Pair skipped | Four attempts remained, below the five-attempt minimum for the pair. |

Both controllers first chose the expected tool on the two started pairs. The run produced one complete pair, one partial pair and one budget-stopped pair. It used 8 of 12 generation attempts and reserved 5,454 of 8,000 tokens. Six responses reported 2,816 input and 602 output tokens. The provider omitted thinking counts, and two attempted generations have no usage. Observed standard-rate equivalents are approximately USD 0.000680 for single SHAP, USD 0.000345 for multi SHAP and USD 0.000429 for multi RAG. The incomplete single RAG case has no total cost estimate. Rate equivalents are not billed costs. [Sanitized live evidence](evidence/phase-03/paired-live.json), [Google Gemini 3.1 Flash-Lite rates](https://aistudio.google.com/docs/pricing#gemini-3.1-flash-lite).

The original single controller remains the default. The limited live sample and transport failures leave comparative quality, latency and cost inconclusive. The multi-agent option is useful when an application needs explicit evidence IDs and deterministic abstention. The full unit suite passed 19 of 19. The local service test verified a multi-agent request through HTTP and PostgreSQL returned the expected evidence ID after repair.

X (Accomplishment): Implemented and compared a selectable evidence-verifying specialist workflow.

Y (Measurement): Paired 43 deterministic cases, with equal 42/43 completion and two correctly routed started live pairs. One live pair completed and one was partial. [Metrics](evidence/phase-03/metrics.json).

Z (Action): Added a coordinator, three tool-backed specialists, and a deterministic verifier while retaining the original controller in the same graph.

CV bullet: Built a coordinator with three MCP-backed explanation specialists and an evidence verifier, then benchmarked it against the original controller on 43 paired synthetic cases.

Status: Verified for the deterministic workload and partial live smoke. Broader comparison remains open.
