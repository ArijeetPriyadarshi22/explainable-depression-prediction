"""Compare both controllers on identical cases, tools, graph and work limits."""
import argparse
import asyncio
import json
import logging
import os
import sqlite3
import sys
import tempfile
from contextlib import asynccontextmanager, closing
from pathlib import Path
from statistics import median, quantiles
from time import perf_counter
from unittest.mock import patch

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from architecture.mcp_modular_agent import mcp_client, agent_controller
from benchmarks import live_provider
from benchmarks.cases import CASES, HELD_OUT, SHAP, RAG, CF
from service import compute
from service.agents import score_claims, specialist_claims
from service.graph import build_graph
from service.runtime import WorkFailed

WORK_LIMIT = 8
CASE_SECONDS = 240
CALL_SECONDS = 65


class PairedRuntime:
    def __init__(self, tool_client):
        self.tool_client = tool_client
        self.attempts = 0
        self.tools = []
        self.evidence = {}

    async def perform(self, fn, *args):
        if self.attempts >= WORK_LIMIT:
            raise WorkFailed("attempt_limit")
        self.attempts += 1
        async with asyncio.timeout(CALL_SECONDS):
            return await fn(*args)

    async def tool(self, action, text):
        self.tools.append(action)
        result = await self.tool_client.call_tool(action, {"text": text})
        if action != "predict_depression":
            self.evidence[action] = result
        return result

    async def compute(self, operation, state):
        if isinstance(self.tool_client, Fixture):
            if operation == "assemble":
                claims = specialist_claims(state["evidence"])
                recognized = [claims[0].text] if claims else []
                extra = ["This proves an unrelated fact."]
                return "\n".join(recognized + extra)
            if state["controller"] == "single":
                observations = [{"tool": action} for action in state["tried"]]
                return agent_controller.deterministic_fallback_action(
                    state["question"], observations, state["tried"], state["allowed"],
                )["action"]
        return await asyncio.to_thread(compute.run, operation, state)


class Fixture:
    def __init__(self, case):
        self.case = case

    async def call_tool(self, name, args):
        if name == self.case.failure:
            raise WorkFailed("synthetic tool failure")
        if name == "predict_depression":
            return {"label": "moderate", "confidence": 0.7}
        contents = {
            SHAP: {"risk_tokens": [{"token": "tired"}]},
            RAG: {"retrieved_docs": [{"symptom_name": "sleep"}]},
            CF: {"best_cf": {"text": "I felt rested.", "flip_success": True}},
        }
        return {"result_type": name.removeprefix("explain_"), "data": contents[name]}


@asynccontextmanager
async def tool_client(case, live):
    if not live:
        yield Fixture(case)
        return
    params = StdioServerParameters(command=sys.executable, args=["-m", "benchmarks.live_provider"],
                                   cwd=mcp_client._project_root(), env=mcp_client._server_env())
    with open(os.devnull, "w") as quiet:
        async with stdio_client(params, errlog=quiet) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield mcp_client.MCPToolClient(session)


def call_rows(db_path, label):
    with closing(sqlite3.connect(db_path)) as db:
        return [
            dict(reserved_tokens=reserved, status=status, usage=json.loads(usage) if usage else None,
                 model_version=version)
            for reserved, status, usage, version in db.execute(
                "SELECT reserved, status, usage, model_version FROM calls WHERE case_id=? ORDER BY id", (label,)
            )
        ]


async def run_case(case, controller, db_path=None):
    label = f"{case.id}/{controller}"
    os.environ["XAI_SMOKE_CASE"] = label
    runtime = None
    result = {}
    error_type = None
    started = perf_counter()
    try:
        async with asyncio.timeout(CASE_SECONDS):
            async with tool_client(case, db_path is not None) as client:
                runtime = PairedRuntime(client)
                graph = build_graph(runtime, None)
                state = await graph.ainvoke({"text": case.text, "question": case.question, "controller": controller})
                result = state["result"]
    except Exception as error:
        error_type = type(error).__name__
    calls = call_rows(db_path, label) if db_path else []
    tools = runtime.tools if runtime else ()
    first = next(iter(tools[1:]), None)
    abstained = result.get("verification") == "abstained"
    return dict(case=case.id, controller=controller, completed=bool(result), abstained=abstained,
                first_route=first, first_route_correct=first in case.allowed,
                evidence=score_claims(result["explanation"], runtime.evidence) if result and not abstained
                else {"supported": 0, "scored": 0},
                verification=result.get("verification"), latency_ms=(perf_counter() - started) * 1000,
                work_attempts=runtime.attempts if runtime else 0, tool_attempts=len(tools),
                model_attempts=sum(call["reserved_tokens"] > 0 for call in calls),
                error_type=error_type, calls=calls)


def summary(results, distributions):
    out = {}
    for controller in ("single", "multi"):
        cases = [row for row in results if row["controller"] == controller]
        totals = dict(cases=len(cases), completed=sum(row["completed"] for row in cases),
                      abstained=sum(row["abstained"] for row in cases),
                      correct_first_route=sum(row["first_route_correct"] for row in cases),
                      tool_attempts=sum(row["tool_attempts"] for row in cases),
                      work_attempts=sum(row["work_attempts"] for row in cases),
                      model_attempts=sum(row["model_attempts"] for row in cases))
        totals["supported"] = sum(row["evidence"]["supported"] for row in cases)
        totals["scored"] = sum(row["evidence"]["scored"] for row in cases)
        if distributions:
            timings = [row["latency_ms"] for row in cases]
            totals.update(p50_ms=median(timings), p95_ms=quantiles(timings, n=100, method="inclusive")[94])
        out[controller] = totals
    return out


async def benchmark(cases, db_path=None):
    results = []
    skipped = []
    for index, case in enumerate(cases):
        if db_path:
            attempts = sum(row["model_attempts"] for row in results)
            reserved = sum(call["reserved_tokens"] for row in results for call in row["calls"])
            # One decision and one final generation per baseline, one final
            # generation per candidate, plus one counterfactual per side.
            minimum = 5 if case.allowed == (CF,) else 3
            if (live_provider.MAX_ATTEMPTS - attempts < minimum
                    or live_provider.MAX_RESERVED - reserved < minimum * live_provider.MAX_OUTPUT):
                skipped.append(dict(case=case.id, reason="insufficient minimum pair budget"))
                continue
        order = ("single", "multi") if index % 2 == 0 else ("multi", "single")
        results.extend([await run_case(case, controller, db_path) for controller in order])
    pairs = [sum(row["completed"] for row in results if row["case"] == case.id) for case in cases]
    return dict(
        mode="Gemini + real MCP + common service graph" if db_path else "deterministic providers and tools + common service graph",
        fixture_version=1, work_limit=WORK_LIMIT, per_call_seconds=CALL_SECONDS, per_case_seconds=CASE_SECONDS,
        warmups=0, repetitions=1, pair_order="alternating", planned_pairs=len(cases),
        complete_pairs=pairs.count(2), partial_pairs=pairs.count(1),
        skipped=skipped, summary=summary(results, not db_path), cases=results,
    )


async def main(live):
    if not live:
        return await benchmark(CASES + HELD_OUT)
    os.environ.pop("XAI_TEST_PROFILE", None)
    key_file = Path("venv/.gemini-key")
    if not os.getenv("GOOGLE_API_KEY") and key_file.is_file():
        os.environ["GOOGLE_API_KEY"] = key_file.read_text().strip()
    if not os.getenv("GOOGLE_API_KEY"):
        raise SystemExit("Set GOOGLE_API_KEY before running the live comparison.")
    os.environ["HF_HUB_OFFLINE"] = "1"
    with tempfile.TemporaryDirectory() as work:
        db_path = Path(work) / "paired.sqlite"
        live_provider.initialize(db_path)
        os.environ["XAI_SMOKE_DB"] = str(db_path)
        with patch("shared.llm_client.call_gemini", live_provider.call_gemini):
            # Explainers import the legacy function while the patch is active.
            result = await benchmark(HELD_OUT, db_path)
    return {**result, "model": live_provider.MODEL, "attempt_limit": live_provider.MAX_ATTEMPTS,
            "token_limit": live_provider.MAX_RESERVED, "max_output": live_provider.MAX_OUTPUT}


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    print(json.dumps(asyncio.run(main(parser.parse_args().live)), indent=2))
