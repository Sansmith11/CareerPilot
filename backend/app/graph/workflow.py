"""Stateful LangGraph construction, routing, and checkpoint integration."""

from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph

from app.graph.nodes import (
    job_analysis_node,
    job_search_node,
    matching_node,
    resume_analysis_node,
    skill_gap_node,
    supervisor_node,
)
from app.graph.state import CareerWorkflowState

NODES = {
    "resume_analysis": resume_analysis_node,
    "job_analysis": job_analysis_node,
    "matching": matching_node,
    "skill_gap": skill_gap_node,
    "job_search": job_search_node,
}


async def _finalize(state: CareerWorkflowState) -> dict[str, Any]:
    from datetime import datetime, timezone

    return {"workflow_status": "completed", "history": [{
        "agent": "workflow", "status": "completed", "detail": "Planned agent steps finished",
        "attempt": 1, "timestamp": datetime.now(timezone.utc).isoformat(),
    }]}


def _next_step(state: CareerWorkflowState) -> str:
    if state.get("workflow_status") in {"failed", "cancelled"}:
        return "end"
    plan = state.get("plan", [])
    return plan[0] if plan else "finish"


def _after_node(current: str, state: CareerWorkflowState) -> str:
    if state.get("workflow_status") == "failed":
        return "finish"
    plan = state.get("plan", [])
    try:
        next_index = plan.index(current) + 1
    except ValueError:
        return "finish"
    return plan[next_index] if next_index < len(plan) else "finish"


def build_workflow(checkpointer: BaseCheckpointSaver[Any] | None = None):
    """Build a workflow with conditional routing and an injectable checkpointer."""
    graph = StateGraph(CareerWorkflowState)
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("finish", _finalize)
    for name, node in NODES.items():
        graph.add_node(name, node)
    graph.add_edge(START, "supervisor")
    destinations = {**{name: name for name in NODES}, "finish": "finish", "end": END}
    graph.add_conditional_edges("supervisor", _next_step, destinations)
    for name in NODES:
        graph.add_conditional_edges(name, lambda state, current=name: _after_node(current, state), destinations)
    graph.add_edge("finish", END)
    return graph.compile(checkpointer=checkpointer)
