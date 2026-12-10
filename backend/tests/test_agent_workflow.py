"""Unit tests for supervisor planning, workflow history, and resumable interrupts."""

import asyncio
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from app.agents.supervisor import SupervisorAgent
from app.graph.workflow import build_workflow
from app.schemas.agent import AgentRunRequest


def test_supervisor_plans_only_needed_nodes() -> None:
    supervisor = SupervisorAgent()
    assert supervisor.plan("Match my resume to this role", 7, 11)["plan"] == [
        "resume_analysis", "job_analysis", "matching"
    ]
    assert supervisor.plan("Analyze resume", 7, None)["plan"] == ["resume_analysis"]
    assert supervisor.plan("Find Python jobs", None, None)["plan"] == ["job_search"]


def test_approval_resume_request_does_not_need_original_prompt() -> None:
    payload = AgentRunRequest(thread_id="workflow-thread", resume_approved=True)
    assert payload.request == ""


def test_invalid_workflow_returns_error_and_history() -> None:
    graph = build_workflow(MemorySaver())
    state = asyncio.run(graph.ainvoke(
        {"request": "Help me decide", "thread_id": "invalid-plan"},
        config={"configurable": {"thread_id": "invalid-plan"}},
    ))
    assert state["workflow_status"] == "failed"
    assert state["errors"]
    assert state["history"][0]["agent"] == "supervisor"


def test_plan_interrupt_can_be_resumed_and_declined() -> None:
    graph = build_workflow(MemorySaver())
    config = {"configurable": {"thread_id": "review-plan"}}
    paused = asyncio.run(graph.ainvoke(
        {"request": "Analyze my resume", "resume_id": 17, "require_plan_approval": True},
        config=config,
    ))
    assert paused["__interrupt__"][0].value["steps"] == ["resume_analysis"]
    resumed = asyncio.run(graph.ainvoke(Command(resume={"approved": False}), config=config))
    assert resumed["workflow_status"] == "cancelled"
    assert resumed["history"][-1]["status"] == "cancelled"
