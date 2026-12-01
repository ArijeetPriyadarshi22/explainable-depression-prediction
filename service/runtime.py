"""Cancelable process boundaries for tools and model operations."""
import asyncio
import json
import os
import signal
import sys

from architecture.mcp_modular_agent.mcp_client import MCPToolClient, _stdio_mcp_session
from service.store import reserve

EXPLANATIONS = ("explain_shap", "explain_rag", "explain_counterfactual")
TOOLS = ("predict_depression", *EXPLANATIONS)


class WorkFailed(Exception):
    pass


class TransientFailure(WorkFailed):
    pass


class Runtime:
    def __init__(self, settings, db, job):
        self.settings = settings
        self.db = db
        self.job = job

    async def perform(self, fn, *args):
        for retry in range(self.settings.attempts_per_call):
            await reserve(self.db, self.job["id"], self.settings.attempt_limit, retry > 0)
            try:
                async with asyncio.timeout(self.settings.call_timeout):
                    return await fn(*args)
            except (TimeoutError, TransientFailure):
                if retry + 1 == self.settings.attempts_per_call:
                    raise WorkFailed("transient_exhausted") from None
                await asyncio.sleep(min(0.1 * (2 ** retry), 1.0))
        raise AssertionError("Invalid retry limit")

    async def tool(self, name, text):
        if name not in TOOLS:
            raise WorkFailed("tool_not_allowed")
        try:
            async with _stdio_mcp_session(self.settings.tool_server, quiet=True) as session:
                value = await MCPToolClient(session).call_tool(name, {"text": text})
        except (OSError, EOFError):
            raise TransientFailure from None
        except Exception as error:
            if isinstance(error, ExceptionGroup) and all(isinstance(item, (OSError, EOFError)) for item in error.exceptions):
                raise TransientFailure from None
            raise WorkFailed("tool_failed") from None
        if not isinstance(value, dict):
            raise WorkFailed("invalid_tool_result")
        return value

    async def compute(self, operation, state):
        env = os.environ.copy()
        env["XAI_TEST_PROFILE"] = "1" if self.settings.fake_provider else "0"
        child = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "service.compute", operation,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL, env=env, start_new_session=True,
        )
        try:
            stdout, _ = await child.communicate(json.dumps(state).encode())
        finally:
            if child.returncode is None:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                await child.wait()
        try:
            result = json.loads(stdout)
        except (ValueError, UnicodeError):
            raise WorkFailed("compute_protocol") from None
        if result.get("failure") == "transient":
            raise TransientFailure
        if "result" not in result or child.returncode:
            raise WorkFailed("compute_failed")
        return result["result"]
