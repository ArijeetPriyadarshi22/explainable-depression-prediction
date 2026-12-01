# Phase 0 evidence manifest

Run ID `p00-local-20261201`. Baseline `691cde1565df281f93b6f512621e77254bb9cd9c`. Feature branch `feat/depression-xai-engineering`. Apple Silicon Mac14,2, macOS 26.7.3, Python 3.11.9, MCP SDK 2.3.0, scikit-learn 1.9.1, SHAP 0.51.0, Torch 2.15.0, FAISS 1.16.0 and pandas 3.1.2.

- `venv/bin/python -m unittest discover -s tests -v` checks the SDK import, fake client contracts, and smoke budget guards.
- `venv/bin/python test_pipeline.py --help` exercises CLI argument setup. `venv/bin/python scripts/run_simple_model_demo.py` exercises the existing local predictor.
- `venv/bin/python -m benchmarks.run` reproduces the [40-case snapshot](deterministic.json), fixture v1, fixed order, zero warmups. The first timing includes first-use imports. The model dependency is deliberately unavailable in this run mode, triggering the prototype's deterministic router.
- `venv/bin/python -m benchmarks.live` uses the real SDK, subprocess server and Gemini REST generation. The [live results](live.json) contain only sanitized case outcomes. No participant input, full prompt, provider key, generated text or raw trace is retained. The transport uses the exact same rendered text for provider token counting and generation. Structured controller output is described in the counted text and no provider-side schema or tools are sent. One candidate, minimal thinking, 192-token ceiling, no retry, 12 attempts and 8,000 reserved tokens. The counterfactual tool uses one candidate-generation round in this profile. [Provider generation parameters](https://aistudio.google.com/api-reference/generate-content) and [thinking token limit](https://aistudio.google.com/docs/thinking#token-limits).
- `venv/bin/python analysis/study_counts.py --phase1 /approved/phase1.csv --phase2 /approved/phase2.csv` emits aggregates only. Approved final inputs are required.
- [Normalized metrics](metrics.json) link denominators to sanitized run artifacts.
