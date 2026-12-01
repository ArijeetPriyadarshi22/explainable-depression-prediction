"""Submit synthetic jobs to a private staging HTTP endpoint and report outcomes."""
import argparse
import asyncio
import json
import os
from statistics import median, quantiles
from time import perf_counter
from uuid import uuid4

import httpx


async def run(count):
    url = os.environ["XAI_SMOKE_URL"]
    headers = {"Authorization": f"Bearer {os.environ['XAI_SMOKE_TOKEN']}"}
    async with httpx.AsyncClient(base_url=url, headers=headers) as client:
        for path in ("/healthz", "/readyz"):
            (await client.get(path)).raise_for_status()

        async def submit(index):
            start = perf_counter()
            response = await client.post("/jobs", json={
                "text": "I felt tired after a long shift.",
                "question": "Which words contributed to the prediction?",
                "controller": "multi" if index % 2 else "single",
            }, headers={"Idempotency-Key": uuid4().hex})
            response.raise_for_status()
            job_id = response.json()["id"]
            async with asyncio.timeout(90):
                while True:
                    status = await client.get(f"/jobs/{job_id}")
                    status.raise_for_status()
                    result = status.json()
                    if result["status"] in {"succeeded", "failed", "cancelled", "timed_out"}:
                        if result["status"] != "succeeded":
                            raise RuntimeError(f"Synthetic job failed with status {result['status']}")
                        return (perf_counter() - start) * 1000
                    await asyncio.sleep(0.25)

        timings = await asyncio.gather(*(submit(index) for index in range(count)))
    return dict(submitted=count, completed=len(timings), concurrent=count, timings_ms=timings,
                p50_ms=median(timings),
                p95_ms=quantiles(timings, n=100, method="inclusive")[94] if count > 1 else None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=2, choices=range(1, 21))
    print(json.dumps(asyncio.run(run(parser.parse_args().count)), indent=2))
