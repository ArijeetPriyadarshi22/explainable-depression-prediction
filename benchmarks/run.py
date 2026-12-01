"""Reproduce the deterministic single-controller snapshot."""
import asyncio
import json
import logging
from statistics import median, quantiles
from time import perf_counter
from unittest.mock import patch

from architecture.mcp_modular_agent import mcp_client
from benchmarks.cases import CASES, CF, RAG, SHAP


class FixtureTools:
    def __init__(self, case):
        self.case = case
        self.calls = []

    async def list_tools(self):
        return [{"name": name} for name in ("predict_depression", SHAP, RAG, CF)]

    async def call_tool(self, name, arguments):
        self.calls.append(name)
        if name == self.case.failure:
            raise TimeoutError("synthetic tool failure")
        if name == "predict_depression":
            return {"label": "moderate", "confidence": 0.7}
        return {"result_type": name.removeprefix("explain_"), "data": {"text": arguments["text"], "original_text": arguments["text"]}}


async def snapshot():
    results = []
    with (patch("shared.llm_client.call_gemini", side_effect=RuntimeError("deterministic offline profile")),
          patch.object(mcp_client, "_generate_final_explanation", return_value="fixture explanation")):
        for case in CASES:
            tools = FixtureTools(case)
            start = perf_counter()
            try:
                result = await mcp_client._run_agent_loop(tools, case.text, case.question, True, 2)
            except TimeoutError:
                result = {}
            elapsed = (perf_counter() - start) * 1000
            first = next(iter(tools.calls[1:]), None)
            results.append(dict(id=case.id, first_route_correct=first in case.allowed,
                                tool_attempts=len(tools.calls), fallback=True,
                                completed=bool(result.get("explanation")), latency_ms=elapsed))
    timings = [item["latency_ms"] for item in results]
    return dict(mode="offline deterministic fallback + fixture tools", fixture_version=1,
                order="fixed", warmups=0, cases=results, p50_ms=median(timings),
                p95_ms=quantiles(timings, n=100, method="inclusive")[94])


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    print(json.dumps(asyncio.run(snapshot()), indent=2))
