"""Read one JSON request from stdin and return one structured result."""
import json
import logging
import os
import sys

from service import agents, provider
from shared import llm_client

from architecture.mcp_modular_agent.agent_controller import decide_next_action, deterministic_fallback_action
from architecture.mcp_modular_agent.mcp_client import _generate_final_explanation, _summarize_observation
from architecture.mcp_modular_agent.serialization import deserialize_result


def run(operation, state):
    fake = os.getenv("XAI_TEST_PROFILE") == "1"
    if operation == "route":
        if state.get("controller") == "multi":
            return agents.coordinate(state["question"], state["allowed"], state["tried"])
        observations = [
            {"step": index, "tool": action, "observation_summary": _summarize_observation(payload)}
            for index, (action, payload) in enumerate(state["evidence"].items(), 1)
        ]
        if fake:
            decision = deterministic_fallback_action(
                state["question"], observations, state["tried"], state["allowed"],
            )
        else:
            decision = decide_next_action(
                state["text"], state["question"], state["prediction"], observations,
                state["tried"], state["allowed"], state["steps"] + 1,
            )
        return decision["action"]
    if fake:
        return "Synthetic evidence assembled."
    raw = dict.fromkeys(("shap", "rag", "counterfactual"))
    for action, payload in state["evidence"].items():
        raw[action.removeprefix("explain_")] = deserialize_result(action, payload)
    return _generate_final_explanation(state["text"], state["prediction"], raw)


def main():
    logging.disable(logging.CRITICAL)
    llm_client.call_gemini = provider.call_gemini
    try:
        result = run(sys.argv[1], json.load(sys.stdin))
    except provider.TransientCall:
        output = {"failure": "transient"}
    except Exception:
        output = {"failure": "operation_failed"}
    else:
        output = {"result": result}
    print(json.dumps(output))


if __name__ == "__main__":
    main()
