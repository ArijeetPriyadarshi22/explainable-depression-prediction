# Architecture and operations

## Run the application

The [repository README](../../README.md) retains the historical Telegram, CLI and study workflow. The asynchronous service runs separately.

```sh
python3 -m venv venv
. venv/bin/activate
python -m pip install -r requirements-service.txt
# Inject XAI_DATABASE_URL and XAI_API_TOKENS from local configuration.
python -m service.worker --migrate
python -m uvicorn service.api:create_app --factory --host 127.0.0.1 --no-access-log
# In another terminal, with the same database URL and an injected GOOGLE_API_KEY.
python -m service.worker
```

`XAI_API_TOKENS` maps bearer secrets to owner names. The API requires a bearer token and an `Idempotency-Key` on `POST /jobs`. Submit a short synthetic `text`, a `question`, and optionally `controller: "multi"`. Poll `GET /jobs/{id}` until the job reaches a terminal state. `POST /jobs/{id}/cancel` returns the updated state. `/healthz` checks the HTTP process, and `/readyz` checks the job and checkpoint tables. Use TLS and a restricted network for deployments.

| Setting | Default or use |
| --- | --- |
| `XAI_DATABASE_URL` | Required PostgreSQL DSN. Use a disposable database for verification commands. |
| `XAI_API_TOKENS` | Required JSON object for API processes. Owner-scoped job operations. |
| `GOOGLE_API_KEY` | Worker Gemini generation. Inject through the environment or an approved secret store. |
| `XAI_DEADLINE_SECONDS` | 120 s total time beginning at job submission. |
| `XAI_CALL_TIMEOUT_SECONDS` | 30 s per attempted operation. |
| `XAI_ATTEMPT_LIMIT` and `XAI_ATTEMPTS_PER_CALL` | 12 durable work reservations and up to 2 attempts per operation. |
| `XAI_CACHE_ONLY` | Enabled by the worker image. Uses the packaged model cache and omits the training examples from the image. |
| `XAI_OTLP_ENDPOINT` | Optional private OTLP HTTP base URL. |
| `XAI_TEST_PROFILE` | Set to `1` for the synthetic provider and MCP fixture in a disposable local environment. |

## Runtime flow

```mermaid
flowchart LR
    Client --> API[FastAPI]
    API --> Queue[(PostgreSQL jobs)]
    Queue --> Worker[Claiming worker]
    Worker --> Predict[Predict]
    Predict --> Route[Single controller or coordinator]
    Route --> Tool[Allowlisted MCP explanation tool]
    Tool --> Route
    Route --> Assemble[Response assembly and optional verification]
    Assemble --> Queue
    Worker --> Checkpoints[(LangGraph checkpoints)]
```

Prediction, routing, tool execution and assembly have checkpointed graph steps. PostgreSQL owns the client-visible job state and attempt budget. A session lock isolates a job to one active worker. After a worker restart, the replacement resumes the same thread. An unfinished operation can repeat and each prior reservation still counts. The durable deadline applies across restarts. A provider request already sent can continue upstream after local cancellation.

The original single controller remains the default. The alternative coordinates tool-backed SHAP, RAG and counterfactual specialists and attaches evidence IDs. It repairs an unsupported response once using validated evidence or abstains. The published scorer measures a narrow structural rubric. User studies and comparative outcomes have their own evidence provenance.

## Reproduce the evidence

```sh
python -m unittest discover -s tests -v
python -m benchmarks.run
python -m benchmarks.paired
XAI_DATABASE_URL="$DISPOSABLE_XAI_DSN" python scripts/verify_service.py --verify-multi
python -m scripts.verify_telemetry
```

The live smoke commands are `python -m benchmarks.live` and `python -m benchmarks.paired --live`. Each command uses one shared 12-attempt and 8,000-reserved-token budget. Run only the authorized paid passes and leave the key in local configuration. The evidence manifests document the exact model and workload.

The [local rollout manifest](evidence/phase-04/manifest.md) records the verified kind path. The [staging recovery runbook](staging-recovery.md) gives the approved AWS path. Both use a private API and synthetic verification jobs. Job data, including input and graph observations, persists in PostgreSQL. Define retention and restricted data access before admitting sensitive data. The local service runs one job per worker process and horizontal scale and provider throughput remain workload-dependent.
