# Phase 2 — Durable asynchronous service

Started at `f54585a` with the user's untracked plan preserved. The ending state is the Phase 2 milestone.

## Changes and execution

- `service/api.py` adds authenticated create, status and cancel endpoints plus health and readiness. Jobs belong to a configured bearer identity. A duplicate idempotency key and payload returns the same job. Reusing the key with a different payload yields HTTP 409.
- `service/store.py` stores jobs, attempts, ownership, deadlines, cancellation and terminal state in PostgreSQL. The worker claims with a session advisory lock. Only the lock holder mutates execution state. Queued cancellation becomes terminal immediately. In-flight cancellation sets a flag, cancels and reaps work, and wins the terminal update if it committed first.
- `service/graph.py` executes prediction, up to three controller decisions, an allowlisted tool per decision, and response assembly. Node checkpoints persist synchronously. `service/worker.py` resumes using the job UUID as graph thread ID. A restart can replay an incomplete node. An external call whose result was never checkpointed can repeat, and its prior reservation still counts. Committed prediction is not repeated in the verified restart case.
- `service/runtime.py`, `service/compute.py`, `service/provider.py`, and `service/tool_server.py` isolate blocking tool and model work behind child processes. Each attempted tool or model operation reserves a durable slot before execution. Per-call timeouts and transient failures can retry within the shared overall deadline and configured attempt limit, with capped backoff. The planner retains its established deterministic fallback. An already-submitted upstream request may run after local cancellation.
- `benchmarks/mcp_service_fixture.py` and `scripts/verify_service.py` test the actual FastAPI, PostgreSQL, LangGraph and stdio transport boundary. Tool results and provider behavior are deterministic fixture implementations. The production routes and tools remain available through the existing CLI and Telegram code.

## Reproduce

Install `requirements-service.txt`. Set `XAI_DATABASE_URL` to a PostgreSQL database and `XAI_API_TOKENS` to the environment's JSON mapping of bearer secrets to owner names. Set `GOOGLE_API_KEY` for the worker's Gemini provider.

```sh
python -m service.worker --migrate
python -m uvicorn service.api:create_app --factory --host 127.0.0.1 --no-access-log
python -m service.worker
```

Run the acceptance workload against a disposable database with `python scripts/verify_service.py`. It verifies idempotency, job isolation, cancellation before and during work, retries, deadlines, concurrent jobs, child cleanup and checkpoint recovery. See the [manifest](evidence/phase-02/manifest.md). The first run exposed PostgreSQL type inference for null JSON results in terminal updates. An explicit JSONB cast resolved it.

## Scope

Local deployments may use direct HTTP on loopback. A staged service requires protected network access and injected secrets. Service job state and checkpoints contain request content and are intended for synthetic staged workloads. The process restart check uses graceful worker termination, and does not establish recovery from an AWS or host outage. Provider-side cancellation and live production-service latency remain unverified.

## Acceptance results

| Check | Observation |
| --- | --- |
| Real service entry points | Uvicorn listened on loopback. Health and database readiness passed. Three concurrent duplicate requests got one ID. Changed payload returned 409 and a different owner received 404. |
| Checkpoint and worker restart | One job recovered in 2.622 s after graceful worker termination. Two worker claims, one prediction and six reserved attempts. |
| Cancel and cleanup | Queued cancellation used zero attempts. In-flight cancellation reached terminal in 71.5 ms. Zero fixture child processes lingered after cancellation or restart. |
| Bounds | One timeout case, one retry exhaustion case with one retry, one exhausted attempt-budget case and zero budget violations. |
| Concurrent execution | Six completions across two workers in three batches of two. Submit-to-terminal p50 2.660 s, p95 3.389 s. |
| Regression | 16 focused and original tests passed with no skips. Pip metadata validation passed. |

X (Accomplishment): Verified a durable asynchronous explanation service.

Y (Measurement): One interrupted job resumed in 2.622 s without rerunning prediction, and six concurrent fixture jobs completed on local PostgreSQL. [Service run](evidence/phase-02/service-run.json).

Z (Action): Built the FastAPI entry points, LangGraph checkpoint flow and PostgreSQL worker with bounded attempts and cancellation.

CV bullet: Built a FastAPI and LangGraph explanation service that resumed an interrupted job from PostgreSQL checkpoints in a local integration test without repeating prediction.

Status: Verified with local PostgreSQL, actual HTTP and MCP transport, and a deterministic provider fixture.
