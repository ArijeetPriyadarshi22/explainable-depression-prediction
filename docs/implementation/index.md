# Depression XAI implementation evidence

| Original claim | Phase owner | Status | Strongest evidence |
| --- | --- | --- | --- |
| Python prototype, bounded ReAct and four MCP tools | 0 | Verified locally and partially live | [Baseline report](phase-00.md), [live smoke](evidence/phase-00/live.json) |
| Project Codex guidance, reusable skills and reviewed work | 1 | Verified by explicit skill invocation and real SDK check. Human review pending. | [Workflow report](phase-01.md) |
| Explanation ratings and Gemini-backed Agentic XAI versus MentaLLaMA | 0 | Historical counts reported. Final-input verification and local MentaLLaMA check blocked. | [Study provenance](phase-00.md#study-provenance) |
| FastAPI, LangGraph and durable PostgreSQL execution | 2 | Verified locally with PostgreSQL and real fixture SDK server | [Service report](phase-02.md), [final local service run](evidence/phase-06/service-run.json) |
| Coordinator, specialists, verifier and paired benchmark | 3 | Deterministic comparison verified. Live pairing partial. | [Controller report](phase-03.md), [paired live results](evidence/phase-03/paired-live.json) |
| Containers, Kubernetes, CI, telemetry and AWS recovery | 4–5 | Local rollout, telemetry and four GitHub CI jobs verified. AWS rollout and recovery blocked. | [Local staging](phase-04.md), [AWS preparation](phase-05.md) |

[Final verification and CV shortlist](phase-06.md) · [Architecture and operations](operations.md) · [Staging recovery runbook](staging-recovery.md)

## Phase reports

[0 Baseline](phase-00.md) · [1 Codex workflow](phase-01.md) · [2 Service](phase-02.md) · [3 Specialists](phase-03.md) · [4 Local staging](phase-04.md) · [5 AWS preparation](phase-05.md) · [6 Handoff](phase-06.md)
