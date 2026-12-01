"""Actual MCP SDK transport with synthetic, deliberately interruptible tools."""
import asyncio
import json
import os
from pathlib import Path

from mcp.server import MCPServer

server = MCPServer("xai-synthetic-fixture")


def event(operation, variant=""):
    path = os.getenv("XAI_FIXTURE_EVENT_FILE")
    counts = 0
    if path:
        file = Path(path)
        if file.exists():
            counts = sum(row["variant"] == variant and row["operation"] == operation
                         for row in map(json.loads, file.read_text().splitlines()))
        with file.open("a") as out:
            out.write(json.dumps(dict(operation=operation, variant=variant, pid=os.getpid())) + "\n")
    return counts


@server.tool()
async def predict_depression(text: str) -> dict:
    event("predict", "restart" if "WAIT_ONCE" in text else "")
    return {"label": "moderate", "confidence": 0.7}


@server.tool()
async def explain_shap(text: str) -> dict:
    """Supply synthetic explanation evidence."""
    if "WAIT_ONCE" in text:
        if not event("shap", "restart"):
            await asyncio.sleep(90)
    elif "SLOW_SHAP" in text:
        event("shap", "slow")
        await asyncio.sleep(90)
    return {"result_type": "shap", "data": {"text": text, "risk_tokens": [{"token": "tired"}]}}


@server.tool()
async def explain_rag(text: str) -> dict:
    return {"result_type": "rag", "data": {"text": text, "retrieved_docs": [{"symptom_name": "sleep"}]}}


@server.tool()
async def explain_counterfactual(text: str) -> dict:
    return {"result_type": "counterfactual", "data": {"original_text": text, "best_cf": {"text": "Rested."}}}


if __name__ == "__main__":
    server.run(transport="stdio")
