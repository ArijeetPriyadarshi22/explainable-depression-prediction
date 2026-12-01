# Phase 1 evidence manifest

Run `p01-local-20261201`, feature branch starting at `545de1e`. macOS 26.7.3 arm64, Python 3.11.9, MCP SDK 2.3.0.

- `venv/bin/python ~/.codex/skills/.system/skill-creator/scripts/quick_validate.py .agents/skills/mcp-regression` returned “Skill is valid!”
- Explicitly loaded and applied the [local skill](../../../../.agents/skills/mcp-regression/SKILL.md) to SDK result handling.
- `venv/bin/python -m unittest discover -s tests -p 'test_mcp*.py' -v` passed 13 tests in 4.674 s with zero skips. One test launched the real subprocess. All inputs were synthetic.
- `git diff --check` and review of the staged transport and workflow diff passed. Human review has no result.
- See [metrics](metrics.json) and the [phase report](../../phase-01.md).
