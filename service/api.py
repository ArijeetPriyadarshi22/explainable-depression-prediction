"""FastAPI submission, polling and cancellation."""
import secrets
from contextlib import asynccontextmanager
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, StringConstraints

from service.config import Settings
from service.store import JobConflict, Store
from service.telemetry import Telemetry


class JobInput(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    controller: Literal["single", "multi"] = "single"


class JobView(BaseModel):
    id: UUID
    status: Literal["queued", "running", "succeeded", "failed", "cancelled", "timed_out"]
    attempts: int
    retries: int
    claims: int
    result: dict | None
    error: str | None


def create_app(settings: Settings | None = None):
    settings = settings or Settings.from_env()
    store = Store(settings.dsn)
    telemetry = Telemetry.from_env("api")

    @asynccontextmanager
    async def lifespan(app):
        try:
            yield
        finally:
            telemetry.shutdown()

    app = FastAPI(title="XAI explanation jobs", lifespan=lifespan)

    @app.middleware("http")
    async def observe_http(request: Request, call_next):
        with telemetry.observe("http") as outcome:
            try:
                response = await call_next(request)
            except Exception:
                return Response(status_code=500)
            outcome[0] = "failed" if response.status_code >= 500 else "rejected" if response.status_code >= 400 else "ok"
            return response
    bearer = HTTPBearer(auto_error=False)

    async def owner(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
        if credentials:
            supplied = credentials.credentials.encode()
            for token, name in settings.tokens.items():
                if secrets.compare_digest(supplied, token.encode()):
                    return name
        raise HTTPException(401, "Bearer token required")

    def view(row):
        if row is None:
            raise HTTPException(404, "Job not found")
        return JobView.model_validate(row)

    @app.get("/healthz")
    async def health():
        return {"status": "ok"}

    @app.get("/readyz")
    async def ready():
        try:
            await store.ready()
        except Exception:
            return Response(status_code=503)
        return {"status": "ready"}

    @app.post("/jobs", status_code=202, response_model=JobView)
    async def create(body: JobInput, user: Annotated[str, Depends(owner)],
                     key: Annotated[str, Header(alias="Idempotency-Key", min_length=1, max_length=128)]):
        try:
            return view(await store.submit(user, key, body.model_dump(), settings.deadline))
        except JobConflict:
            raise HTTPException(409, "Idempotency key already used for a different request") from None

    @app.get("/jobs/{job_id}", response_model=JobView)
    async def get(job_id: UUID, user: Annotated[str, Depends(owner)]):
        return view(await store.get(user, job_id))

    @app.post("/jobs/{job_id}/cancel", response_model=JobView)
    async def cancel(job_id: UUID, user: Annotated[str, Depends(owner)]):
        return view(await store.cancel(user, job_id))

    return app
