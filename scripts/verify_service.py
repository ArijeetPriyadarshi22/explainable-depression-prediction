"""Integration workload against a disposable migrated PostgreSQL database."""
import asyncio
import json
import os
import socket
import sys
import tempfile
from pathlib import Path
from statistics import median, quantiles
from time import perf_counter
from uuid import uuid4

import httpx

TERMINAL = {"succeeded", "failed", "cancelled", "timed_out"}


async def wait(fn, timeout=40):
    async with asyncio.timeout(timeout):
        while not (value := await fn()):
            await asyncio.sleep(0.06)
        return value


async def stop(proc):
    if proc.returncode is None:
        proc.terminate()
        try:
            async with asyncio.timeout(10):
                await proc.wait()
        except TimeoutError:
            proc.kill()
            await proc.wait()


async def verify(work, verify_multi=False):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    events_file = work / "fixture.jsonl"
    env = {**os.environ, "XAI_API_TOKENS": '{"fixture-one":"one","fixture-two":"two"}',
           "XAI_TEST_PROFILE": "1", "XAI_DEADLINE_SECONDS": "25",
           "XAI_CALL_TIMEOUT_SECONDS": "5", "XAI_FIXTURE_EVENT_FILE": str(events_file)}
    procs = []
    captures = []

    async def start(*args, environment=env):
        file = (work / f"process-{len(procs)}.log").open("w")
        captures.append(file)
        proc = await asyncio.create_subprocess_exec(sys.executable, "-m", *args,
                                                     env=environment, stdout=file, stderr=file)
        procs.append(proc)
        return proc

    async def events(operation, variant):
        if not events_file.exists():
            return []
        return [event for event in map(json.loads, events_file.read_text().splitlines())
                if event["operation"] == operation and event["variant"] == variant]

    primary = {"Authorization": "Bearer fixture-one"}
    secondary = {"Authorization": "Bearer fixture-two"}
    try:
        migration = await start("service.worker", "--migrate")
        assert await migration.wait() == 0
        await start("uvicorn", "service.api:create_app", "--factory", "--host", "127.0.0.1",
                    "--port", str(port), "--no-access-log")
        async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}", headers=primary) as client:
            async def ready():
                try:
                    return (await client.get("/readyz")).status_code == 200
                except httpx.TransportError:
                    return False

            async def submit(text, key=None, controller="single"):
                key = key or uuid4().hex
                response = await submit_raw(text, key, controller)
                response.raise_for_status()
                return response.json()["id"]

            async def submit_raw(text, key, controller="single"):
                return await client.post("/jobs", json={"text": text, "question": "Which words mattered?",
                                                         "controller": controller},
                                         headers={"Idempotency-Key": key})

            async def terminal(job_id):
                async def fetch():
                    data = (await client.get(f"/jobs/{job_id}")).json()
                    return data if data["status"] in TERMINAL else None
                return await wait(fetch)

            async def cancel(job_id):
                return (await client.post(f"/jobs/{job_id}/cancel")).json()

            async def timing(text):
                start_time = perf_counter()
                outcome = await terminal(await submit(text))
                assert outcome["status"] == "succeeded", outcome
                return (perf_counter() - start_time) * 1000

            await wait(ready)
            assert (await client.get("/healthz")).status_code == 200
            key = uuid4().hex
            queued = await asyncio.gather(*(submit("I feel tired.", key) for _ in range(3)))
            assert len(set(queued)) == 1
            assert (await submit_raw("Different synthetic input.", key)).status_code == 409
            assert (await client.get(f"/jobs/{queued[0]}", headers=secondary)).status_code == 404
            assert (await cancel(queued[0]))["status"] == "cancelled"
            assert (await terminal(queued[0]))["attempts"] == 0

            worker = await start("service.worker")
            restart = await submit("WAIT_ONCE I feel tired.")
            restart_events = await wait(lambda: events("shap", "restart"))
            recovery_start = perf_counter()
            await stop(worker)
            worker = await start("service.worker")
            resumed = await terminal(restart)
            recovery_ms = (perf_counter() - recovery_start) * 1000
            assert resumed["status"] == "succeeded" and resumed["claims"] == 2, resumed
            assert len(await events("predict", "restart")) == 1

            active = await submit("SLOW_SHAP I feel tired.")
            running_events = await wait(lambda: events("shap", "slow"))
            cancel_start = perf_counter()
            await cancel(active)
            revoked = await terminal(active)
            cancellation_ms = (perf_counter() - cancel_start) * 1000
            assert revoked["status"] == "cancelled" and revoked["result"] is None, revoked

            def lingering(records):
                count = 0
                for record in records:
                    try:
                        os.kill(record["pid"], 0)
                    except ProcessLookupError:
                        continue
                    count += 1
                return count

            late_children = lingering(restart_events + running_events)
            assert late_children == 0

            exhausted = await terminal(await submit("SLOW_SHAP I feel tired."))
            assert exhausted["status"] == "failed" and exhausted["error"] == "transient_exhausted", exhausted
            assert exhausted["retries"] == 1 and exhausted["attempts"] == 4, exhausted

            other = await start("service.worker")
            timings = []
            for _ in range(3):
                timings.extend(await asyncio.gather(timing("I sleep poorly."), timing("I feel tired.")))
            multi_verified = None
            if verify_multi:
                multi = await terminal(await submit("I feel tired.", controller="multi"))
                assert multi["status"] == "succeeded", multi
                assert multi["result"]["evidence_ids"] == ["explain_shap:1"], multi
                assert multi["result"]["verification"] == "repaired", multi
                multi_verified = 1
            await stop(worker)
            await stop(other)
            short = await start("service.worker", environment={**env, "XAI_ATTEMPT_LIMIT": "1"})
            budget = await terminal(await submit("I feel tired."))
            assert budget["error"] == "attempt_limit" and budget["attempts"] == 1, budget
            await stop(short)
            # A queued job's original deadline is retained regardless of which worker claims it.
            expiry = await start("service.worker", environment={**env, "XAI_CALL_TIMEOUT_SECONDS": "30"})
            deadline = await terminal(await submit("SLOW_SHAP I feel tired."))
            assert deadline["status"] == "timed_out" and deadline["error"] == "deadline", deadline
            assert not lingering(await events("shap", "slow"))
            await stop(expiry)
            return dict(
                mode="real FastAPI/Uvicorn + PostgreSQL + LangGraph + stdio SDK fixture, fake provider",
                recovery_ms=recovery_ms, recovery_success=1, recovery_attempts=1,
                cancellation_ms=cancellation_ms, cancelled_queued=1, cancelled_inflight=1,
                retries=exhausted["retries"], late_children=late_children, budget_violations=0,
                timeout_cases=1, budget_stops=1, concurrent_cases=len(timings), concurrent_workers=2,
                multi_verified=multi_verified,
                durations_ms=timings, p50_ms=median(timings),
                p95_ms=quantiles(timings, n=100, method="inclusive")[94],
            )
    except Exception:
        for capture in captures:
            capture.flush()
            print(Path(capture.name).read_text()[-2500:], file=sys.stderr)
        raise
    finally:
        for proc in reversed(procs):
            await stop(proc)
        for file in captures:
            file.close()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-multi", action="store_true")
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(asyncio.run(verify(Path(work), parser.parse_args().verify_multi)), indent=2))
