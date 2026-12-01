"""Durable claimant and LangGraph checkpoint recovery entry point."""
import argparse
import asyncio
import logging
import os
import signal

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from service.config import Settings
from service.graph import build_graph
from service.runtime import Runtime, WorkFailed
from service.store import LimitReached, Store, finish
from service.telemetry import Telemetry


async def watch_cancel(db, job_id, poll):
    while True:
        cursor = await db.execute("SELECT cancel_requested FROM xai_jobs WHERE id=%s", (job_id,))
        if (await cursor.fetchone())["cancel_requested"]:
            return
        await asyncio.sleep(poll)


async def execute(settings, saver, db, job):
    graph = build_graph(Runtime(settings, db, job), saver)
    config = {"configurable": {"thread_id": str(job["id"])}}

    async def run():
        snapshot = await graph.aget_state(config)
        if snapshot.values.get("result") and not snapshot.next:
            return snapshot.values
        return await graph.ainvoke(None if snapshot.next else job["payload"], config, durability="sync")

    if job["cancel_requested"] or job["remaining"] <= 0:
        return await finish(db, job["id"], "timed_out", error="deadline")

    status, result, error = "failed", None, "execution_failed"
    work = asyncio.create_task(run())
    monitor = asyncio.create_task(watch_cancel(db, job["id"], settings.poll))
    try:
        async with asyncio.timeout(float(job["remaining"])):
            done, _ = await asyncio.wait((work, monitor), return_when=asyncio.FIRST_COMPLETED)
            if monitor in done:
                monitor.result()
                status, error = "cancelled", None
            else:
                result = work.result()["result"]
                status, error = "succeeded", None
    except TimeoutError:
        status, error = "timed_out", "deadline"
    except LimitReached:
        error = "attempt_limit"
    except WorkFailed as exc:
        error = str(exc)
    except Exception as exc:
        logging.getLogger(__name__).warning("Job execution exception type=%s", type(exc).__name__)
    finally:
        for task in (work, monitor):
            if not task.done():
                task.cancel()
        await asyncio.gather(work, monitor, return_exceptions=True)
    return await finish(db, job["id"], status, result, error)


async def serve(settings, migrate_only=False):
    os.environ["LANGSMITH_TRACING"] = "false"
    os.environ["LANGCHAIN_TRACING_V2"] = "false"
    store = Store(settings.dsn)
    async with AsyncPostgresSaver.from_conn_string(settings.dsn) as saver:
        if migrate_only:
            await store.setup()
            async with await store.connect() as connection:
                await connection.execute("SELECT pg_advisory_lock(-74127311)")
                await saver.setup()
            return
        await store.ready()
        task = asyncio.current_task()
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, task.cancel)
        telemetry = Telemetry.from_env("worker")
        try:
            while True:
                async with store.claim() as (db, job):
                    if job:
                        with telemetry.observe("job") as outcome:
                            status = await execute(settings, saver, db, job)
                            outcome[0] = "ok" if status == "succeeded" else status
                        continue
                await asyncio.sleep(settings.poll)
        except asyncio.CancelledError:
            pass
        finally:
            telemetry.shutdown()


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--migrate", action="store_true")
    asyncio.run(serve(Settings.from_env(api=False), parser.parse_args().migrate))
