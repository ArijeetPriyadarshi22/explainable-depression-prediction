"""Atomic job ownership, idempotency, cancellation and attempt reservations."""
from contextlib import asynccontextmanager
from uuid import uuid4

from psycopg import AsyncConnection
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


SCHEMA = """
CREATE TABLE IF NOT EXISTS xai_jobs (
    lock_id bigserial PRIMARY KEY,
    id uuid NOT NULL UNIQUE,
    owner text NOT NULL,
    request_key text NOT NULL,
    payload jsonb NOT NULL,
    status text NOT NULL DEFAULT 'queued',
    deadline timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    cancel_requested boolean NOT NULL DEFAULT false,
    attempts integer NOT NULL DEFAULT 0,
    retries integer NOT NULL DEFAULT 0,
    claims integer NOT NULL DEFAULT 0,
    result jsonb,
    error text,
    UNIQUE (owner, request_key)
);
CREATE INDEX IF NOT EXISTS xai_available_jobs ON xai_jobs (lock_id)
    WHERE status IN ('queued', 'running');
"""


class JobConflict(Exception):
    pass


class LimitReached(Exception):
    pass


class Store:
    def __init__(self, dsn):
        self.dsn = dsn

    async def connect(self):
        return await AsyncConnection.connect(self.dsn, autocommit=True, row_factory=dict_row,
                                             connect_timeout=5,
                                             options="-c statement_timeout=5000")

    async def setup(self):
        async with await self.connect() as db:
            await db.execute("SELECT pg_advisory_lock(-74127311)")
            await db.execute(SCHEMA)

    async def ready(self):
        async with await self.connect() as db:
            await db.execute("SELECT id FROM xai_jobs LIMIT 1")
            await db.execute("SELECT thread_id FROM checkpoints LIMIT 1")

    async def submit(self, owner, key, payload, deadline):
        async with await self.connect() as db:
            cursor = await db.execute("""
                INSERT INTO xai_jobs (id, owner, request_key, payload, deadline)
                VALUES (%s, %s, %s, %s, clock_timestamp() + %s * interval '1 second')
                ON CONFLICT (owner, request_key) DO NOTHING RETURNING *
                """, (uuid4(), owner, key, Jsonb(payload), deadline))
            row = await cursor.fetchone()
            if row:
                return row
            cursor = await db.execute("SELECT * FROM xai_jobs WHERE owner=%s AND request_key=%s", (owner, key))
            row = await cursor.fetchone()
            if {"controller": "single", **row["payload"]} != {"controller": "single", **payload}:
                raise JobConflict
            return row

    async def get(self, owner, job_id):
        async with await self.connect() as db:
            result = await db.execute("SELECT * FROM xai_jobs WHERE owner=%s AND id=%s", (owner, job_id))
            return await result.fetchone()

    async def cancel(self, owner, job_id):
        async with await self.connect() as db:
            result = await db.execute("""
                UPDATE xai_jobs SET
                    cancel_requested = cancel_requested OR status IN ('queued', 'running'),
                    status = CASE WHEN status='queued' THEN 'cancelled' ELSE status END
                WHERE owner=%s AND id=%s RETURNING *
                """, (owner, job_id))
            return await result.fetchone()

    @asynccontextmanager
    async def claim(self):
        async with await self.connect() as db:
            ids = await db.execute("SELECT lock_id FROM xai_jobs WHERE status IN ('queued','running') ORDER BY lock_id")
            async for row in ids:
                lock_id = row["lock_id"]
                lock = await db.execute("SELECT pg_try_advisory_lock(%s) AS locked", (lock_id,))
                if not (await lock.fetchone())["locked"]:
                    continue
                claimed = await db.execute("""
                    UPDATE xai_jobs SET status='running', claims=claims+1
                    WHERE lock_id=%s AND status IN ('queued','running') RETURNING *,
                        extract(epoch FROM deadline - clock_timestamp()) AS remaining
                    """, (lock_id,))
                job = await claimed.fetchone()
                if job:
                    yield db, job
                    return
                await db.execute("SELECT pg_advisory_unlock(%s)", (lock_id,))
            yield None, None


async def reserve(db, job_id, limit, retry):
    cursor = await db.execute("""
        UPDATE xai_jobs SET attempts=attempts+1, retries=retries+%s
        WHERE id=%s AND attempts<%s AND status='running' AND NOT cancel_requested
            AND deadline>clock_timestamp() RETURNING id
        """, (int(retry), job_id, limit))
    if not await cursor.fetchone():
        raise LimitReached


async def finish(db, job_id, status, result=None, error=None):
    cursor = await db.execute("""
        UPDATE xai_jobs SET
            status = CASE WHEN cancel_requested THEN 'cancelled'
                WHEN deadline <= statement_timestamp() THEN 'timed_out' ELSE %s END,
            result = CASE WHEN NOT cancel_requested AND deadline > statement_timestamp() THEN %s::jsonb END,
            error = CASE WHEN cancel_requested THEN NULL
                WHEN deadline <= statement_timestamp() THEN 'deadline' ELSE %s END
        WHERE id=%s AND status='running' RETURNING status
        """, (status, Jsonb(result) if result is not None else None, error, job_id))
    row = await cursor.fetchone()
    return row["status"] if row else "failed"
