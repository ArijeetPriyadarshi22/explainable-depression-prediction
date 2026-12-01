# Phase 1 — Repository Codex workflow

Started at `545de1e` with the user's untracked plan preserved. The ending state is the Phase 1 milestone.

- [AGENTS.md](../../AGENTS.md) records the current entry points, synthetic and historical data boundaries, preserved interfaces and phase evidence checklist.
- [mcp-regression](../../.agents/skills/mcp-regression/SKILL.md) was discoverable by repository path and applied explicitly in this session. A fresh Codex session's automatic skill listing was not checked.
- The task was to verify actual SDK success and failure envelopes. [The MCP client](../../architecture/mcp_modular_agent/mcp_client.py) now raises on an SDK error before payload extraction. This lets existing fallback or failure handling see the tool error instead of sending it to the result deserializer.
- [The stdio regression](../../tests/test_mcp_stdio.py) starts the actual service subprocess, discovers all four tools, calls the real predictor with synthetic text, and verifies rejection of invalid SHAP arguments. It adds one integration test without invoking Gemini.
- The skill validator passed. The focused run passed 13 of 13 tests, including one real SDK integration and the existing contract checks. The change received Codex diff review. Human review is pending. See the [command and evidence manifest](evidence/phase-01/manifest.md).

X (Accomplishment): Made MCP transport checks repeatable for repository work.

Y (Measurement): One skill invocation closed one transport contract gap. Thirteen focused tests passed on MCP SDK 2.3.0, including four-tool discovery and both envelope outcomes over real stdio. [Metrics](evidence/phase-01/metrics.json).

Z (Action): Authored repository guidance, added a reusable skill and used it to fix and test MCP error handling.

CV bullet: Established a reusable Codex regression workflow and validated four MCP tools over real stdio, including successful prediction and SDK error handling.

Status: Verified locally. Human review and fresh-session automatic discovery are pending.
