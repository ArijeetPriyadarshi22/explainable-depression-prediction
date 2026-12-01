---
name: mcp-regression
description: Verify changes to this repository's MCP tools, result envelopes, ReAct routing, or fixed-tool study integration.
---

1. Inspect `architecture/mcp_modular_agent/{mcp_client,mcp_server,serialization,agent_controller}.py` and `tests/test_mcp_modular_agent.py`. Preserve the four-tool contract, one initial prediction, three routing decisions and existing fixed-tool mapping. Report routing limits and total tool attempts separately.
2. Run `python -m unittest discover -s tests -p 'test_mcp*.py' -v`. When transport behavior changes, verify against the actual installed Python SDK over stdio. Check both structured success and SDK error envelopes before deserializing. Use synthetic text and a provider-free tool such as prediction or SHAP. Use fixed responses for routing tests.
3. Review the diff. Record the SDK version, checks, fake and actual transport coverage, and any live paths that remain unverified. Follow the separate live benchmark budget when authorized live generation is in scope.
