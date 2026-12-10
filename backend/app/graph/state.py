"""Typed shared state for CareerPilot's LangGraph workflows."""

import operator
from typing import Annotated, Any, TypedDict


class CareerWorkflowState(TypedDict, total=False):
    """Checkpointed input, plan, agent outputs, and append-only execution history."""

    request: str
    resume_id: int | None
    job_id: int | None
    thread_id: str
    owner_user_id: int
    require_plan_approval: bool
    intent: str
    plan: list[str]
    workflow_status: str
    errors: Annotated[list[str], operator.add]
    history: Annotated[list[dict[str, Any]], operator.add]
    resume_analysis: dict[str, Any]
    job_analysis: dict[str, Any]
    match_report: dict[str, Any]
    skill_gap_report: dict[str, Any]
    search_results: list[dict[str, Any]]
