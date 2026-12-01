"""Budgeted, synthetic local SDK + Gemini smoke. Prints aggregate evidence only."""
import asyncio
import json
import logging
import os
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from architecture.mcp_modular_agent import mcp_client
from benchmarks import live_provider
from benchmarks.cases import HELD_OUT


class ObservedTools(mcp_client.MCPToolClient):
    def __init__(self, session):
        super().__init__(session)
        self.attempts = []
        self.evidence = {}

    async def call_tool(self, name, arguments):
        self.attempts.append(name)
        result = await self.session.call_tool(name, arguments)
        if result.is_error:
            raise RuntimeError("MCP tool returned an error")
        payload = mcp_client._extract_tool_payload(result)
        if name != "predict_depression":
            self.evidence[name] = payload.get("data", {})
        return payload


def evidence_match(answer, evidence):
    """Minimum observable grounding: one literal tool evidence span per tool."""
    hits = []
    for tool, data in evidence.items():
        if tool == "explain_shap":
            spans = [item["token"] for item in data.get("risk_tokens", ())]
        elif tool == "explain_rag":
            spans = [item["symptom_name"] for item in data.get("retrieved_docs", ())]
        else:
            spans = [(data.get("best_cf") or {}).get("text", "")]
        hits.append(any(span and span.casefold() in answer.casefold() for span in spans))
    return dict(tool_evidence_groups=len(hits), literal_matches=sum(hits))


async def run_case(case, db_path):
    os.environ["XAI_SMOKE_CASE"] = case.id
    env = mcp_client._server_env()
    env["LOG_LEVEL"] = "ERROR"
    params = StdioServerParameters(command=sys.executable, args=["-m", "benchmarks.live_provider"],
                                   cwd=mcp_client._project_root(), env=env)
    tools = None
    answer = ""
    error_type = None
    start = perf_counter()
    try:
        async with asyncio.timeout(100):
            with open(os.devnull, "w") as quiet:
                async with stdio_client(params, errlog=quiet) as (read, write):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        tools = ObservedTools(session)
                        result = await mcp_client._run_agent_loop(tools, case.text, case.question, False, 2)
                        answer = result["explanation"]
    except Exception as error:
        error_type = type(error).__name__
    with closing(sqlite3.connect(db_path)) as db:
        calls = [
            dict(reserved_tokens=reserved, status=status, usage=json.loads(usage) if usage else None,
                 model_version=version)
            for reserved, status, usage, version in db.execute(
                "SELECT reserved, status, usage, model_version FROM calls WHERE case_id=? ORDER BY id", (case.id,)
            )
        ]
    attempts = tools.attempts if tools else []
    first = next(iter(attempts[1:]), None)
    return dict(id=case.id, completed=bool(answer), first_route=first, first_route_correct=first in case.allowed,
                tool_attempts=len(attempts), model_attempts=sum(call["reserved_tokens"] > 0 for call in calls),
                latency_ms=round((perf_counter() - start) * 1000, 3), error_type=error_type,
                evidence=evidence_match(answer, tools.evidence if tools else {}), calls=calls)


async def main():
    key_file = Path("venv/.gemini-key")
    if not os.environ.get("GOOGLE_API_KEY") and key_file.is_file():
        os.environ["GOOGLE_API_KEY"] = key_file.read_text().strip()
    if not os.environ.get("GOOGLE_API_KEY"):
        raise SystemExit("Set GOOGLE_API_KEY before running the live smoke.")
    os.environ["HF_HUB_OFFLINE"] = "1"
    with tempfile.TemporaryDirectory() as work:
        db_path = Path(work) / "budget.sqlite"
        live_provider.initialize(db_path)
        os.environ["XAI_SMOKE_DB"] = str(db_path)
        with patch("shared.llm_client.call_gemini", live_provider.call_gemini):
            results = [await run_case(case, db_path) for case in HELD_OUT]
    print(json.dumps(dict(mode="live Gemini + local stdio MCP", model=live_provider.MODEL, fixture_version=1,
                          warmups=0, attempt_limit=live_provider.MAX_ATTEMPTS,
                          reservation_limit=live_provider.MAX_RESERVED, max_output=live_provider.MAX_OUTPUT,
                          cases=results), indent=2))


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    asyncio.run(main())
