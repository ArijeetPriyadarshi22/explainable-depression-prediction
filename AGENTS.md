# Depression XAI repository guidance

- Use the checkout's Python environment. Install `requirements.txt` before local tests.
- Run `python -m unittest discover -s tests -v` from the root. The CLI starts at `python test_pipeline.py --help` and the predictor demo at `python scripts/run_simple_model_demo.py`.
- Preserve the Telegram entry point `bot.py`, the CLI use cases, the fixed-tool study mapping and the four public stdio MCP tools.
- For MCP changes, use [mcp-regression](.agents/skills/mcp-regression/SKILL.md). Mocked tests, real local stdio integration and Gemini-backed tests exercise different layers.
- Keep service and benchmark inputs synthetic. Use only approved local exports for historical study counts. Keep participant records, credentials, raw prompts and raw traces out of new tracked evidence.
- For a phase milestone, record starting revision, changed paths, reproduction commands, executed checks, metrics denominators, limitations and CV evidence. Update [the implementation index](docs/implementation/index.md). Preserve unrelated dirty files and review the staged diff before committing.
- Use `python -m benchmarks.run` for the offline baseline. Run paid smoke checks only within the requested shared attempt and token caps. Local manifests and Terraform validation do not establish deployment.
