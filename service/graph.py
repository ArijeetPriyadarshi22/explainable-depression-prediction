"""Checkpointed prediction, ReAct routing, tool execution and assembly."""
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from architecture.mcp_modular_agent.agent_controller import MAX_STEPS
from service.agents import verify
from service.runtime import EXPLANATIONS, WorkFailed


class WorkflowState(TypedDict, total=False):
    text: str
    question: str
    controller: str
    prediction: dict
    evidence: dict
    tried: list[str]
    allowed: list[str]
    steps: int
    action: str
    result: dict


class Result(BaseModel):
    prediction: str
    confidence: float = Field(ge=0, le=1)
    tools: list[str]
    explanation: str = Field(min_length=1, max_length=10000)
    evidence_ids: list[str] = Field(default_factory=list)
    verification: str | None = None


def build_graph(runtime, checkpointer):
    async def predict(state):
        prediction = await runtime.perform(runtime.tool, "predict_depression", state["text"])
        if not isinstance(prediction.get("label"), str) or not isinstance(prediction.get("confidence"), (int, float)):
            raise WorkFailed("invalid_prediction")
        return {"prediction": prediction, "allowed": list(EXPLANATIONS), "evidence": {}, "tried": [], "steps": 0}

    async def route(state):
        action = await runtime.perform(runtime.compute, "route", state)
        if action != "finish" and (action not in EXPLANATIONS or action in state["tried"]):
            raise WorkFailed("invalid_action")
        if action == "finish" and not state["evidence"] and "explain_shap" not in state["tried"]:
            action = "explain_shap"
        return {"action": action, "steps": state["steps"] + 1}

    async def explain(state):
        action = state["action"]
        payload = await runtime.perform(runtime.tool, action, state["text"])
        if payload.get("result_type") != action.removeprefix("explain_") or not isinstance(payload.get("data"), dict):
            raise WorkFailed("invalid_evidence")
        return {"evidence": {**state["evidence"], action: payload}, "tried": [*state["tried"], action]}

    async def assemble(state):
        if not state["evidence"]:
            raise WorkFailed("no_evidence")
        answer = await runtime.perform(runtime.compute, "assemble", state)
        ids = []
        verification = None
        if state.get("controller") == "multi":
            answer, ids, verification = verify(answer, state["evidence"])
        result = Result(prediction=state["prediction"]["label"], confidence=state["prediction"]["confidence"],
                        tools=list(state["evidence"]), explanation=answer,
                        evidence_ids=ids, verification=verification)
        return {"result": result.model_dump()}

    graph = StateGraph(WorkflowState)
    graph.add_node("predict", predict)
    graph.add_node("route", route)
    graph.add_node("explain", explain)
    graph.add_node("assemble", assemble)
    graph.add_edge(START, "predict")
    graph.add_edge("predict", "route")
    graph.add_conditional_edges("route", lambda state: "assemble" if state["action"] == "finish" else "explain",
                                ["assemble", "explain"])
    graph.add_conditional_edges("explain", lambda state: "assemble" if state["steps"] >= MAX_STEPS else "route",
                                ["assemble", "route"])
    graph.add_edge("assemble", END)
    return graph.compile(checkpointer=checkpointer)
