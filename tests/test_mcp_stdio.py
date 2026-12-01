"""Contract coverage for SDK tool results from the actual application server."""
import asyncio
import importlib.util
import unittest

from architecture.mcp_modular_agent.mcp_client import MCPToolClient, _stdio_mcp_session


@unittest.skipUnless(importlib.util.find_spec("mcp"), "MCP SDK is unavailable")
class MCPStdioTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_server_discovery_prediction_and_error(self):
        async with asyncio.timeout(45):
            async with _stdio_mcp_session() as session:
                client = MCPToolClient(session)
                names = {tool["name"] for tool in await client.list_tools()}
                self.assertEqual(names, {
                    "predict_depression", "explain_shap", "explain_rag", "explain_counterfactual",
                })
                prediction = await client.call_tool(
                    "predict_depression", {"text": "I felt tired after a long shift."}
                )
                self.assertEqual(len(prediction["probabilities"]), 3)
                with self.assertRaisesRegex(RuntimeError, "explain_shap returned an error"):
                    await client.call_tool("explain_shap", {})
