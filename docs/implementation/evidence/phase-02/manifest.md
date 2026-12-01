# Phase 2 evidence manifest

Run `p02-local-20261201` on macOS 26.7.3 arm64, Python 3.11.9, PostgreSQL 17.12, FastAPI 0.165.0, Uvicorn 0.55.0, LangGraph 1.2.25, checkpoint-postgres 3.2.1, Psycopg 3.3.9 and MCP SDK 2.3.0. Starting revision `f54585a`.

- `python -m pip install -r requirements-service.txt` installs the pinned service packages and legacy dependencies.
- Start a private disposable PostgreSQL instance and create an empty database. Set `XAI_DATABASE_URL` to that database. Run `python scripts/verify_service.py`. It starts the migration, actual HTTP entry point and separate worker processes. Its stdio subprocess is a real SDK server with synthetic tool implementations. No live model call is made.
- `python -m unittest discover -s tests -v` checks the legacy path and smoke guards. `python -m pip check` checks installed package metadata.
- [Service report](service-run.json) has observed timings and workload details. [Normalized metrics](metrics.json) link to the same sanitized artifact.
