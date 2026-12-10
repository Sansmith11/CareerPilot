"""LangGraph nodes and database adapters for CareerPilot agents."""

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

from langgraph.types import interrupt

from app.agents.supervisor import SupervisorAgent
from app.config import settings
from app.graph.state import CareerWorkflowState
from app.mcp.client import CareerPilotMCPClient

logger = logging.getLogger(__name__)
mcp_client = CareerPilotMCPClient()


def _event(agent: str, status: str, detail: str, attempt: int = 1) -> dict[str, Any]:
    return {"agent": agent, "status": status, "detail": detail, "attempt": attempt,
            "timestamp": datetime.now(timezone.utc).isoformat()}


async def _run_agent(
    agent_name: str,
    operation: Callable[[], Awaitable[dict[str, Any]]],
    result_key: str,
    detail: str,
) -> dict[str, Any]:
    """Retry transient failures and append each attempt to workflow history."""
    events: list[dict[str, Any]] = []
    max_attempts = max(settings.agent_max_retries, 0) + 1
    for attempt in range(1, max_attempts + 1):
        try:
            result = await operation()
            events.append(_event(agent_name, "completed", detail, attempt))
            return {result_key: result, "history": events}
        except Exception as exc:
            logger.warning("Agent %s failed on attempt %s: %s", agent_name, attempt, type(exc).__name__)
            events.append(_event(agent_name, "retrying" if attempt < max_attempts else "failed", type(exc).__name__, attempt))
            retryable = not isinstance(exc, (ValueError, KeyError))
            if attempt < max_attempts and retryable:
                await asyncio.sleep(min(0.1 * (2 ** (attempt - 1)), 0.5))
            elif retryable:
                break
            else:
                events[-1]["status"] = "failed"
                break
    return {
        "history": events,
        "errors": [f"{agent_name} failed after {max_attempts} attempts. See server logs for details."],
        "workflow_status": "failed",
    }


async def supervisor_node(state: CareerWorkflowState) -> dict[str, Any]:
    plan = SupervisorAgent().plan(state.get("request", ""), state.get("resume_id"), state.get("job_id"))
    if plan["workflow_status"] == "failed":
        return {**plan, "history": [_event("supervisor", "failed", plan["errors"][0])]}
    if state.get("require_plan_approval"):
        decision = interrupt({"kind": "workflow_plan", "intent": plan["intent"], "steps": plan["plan"]})
        if not isinstance(decision, dict) or not decision.get("approved"):
            return {**plan, "workflow_status": "cancelled",
                    "history": [_event("supervisor", "cancelled", "Plan was not approved")]}
    return {**plan, "history": [_event("supervisor", "completed", f"Planned {len(plan['plan'])} agent step(s)")]}


async def resume_analysis_node(state: CareerWorkflowState) -> dict[str, Any]:
    async def operation() -> dict[str, Any]:
        return await mcp_client.call_tool("analyze_resume", {
            "resume_id": state["resume_id"], "owner_user_id": state["owner_user_id"]
        })

    return await _run_agent("resume_analysis", operation, "resume_analysis", "Resume structured")


async def job_analysis_node(state: CareerWorkflowState) -> dict[str, Any]:
    async def operation() -> dict[str, Any]:
        return await mcp_client.call_tool("analyze_job_description", {
            "job_id": state["job_id"], "owner_user_id": state["owner_user_id"]
        })

    return await _run_agent("job_analysis", operation, "job_analysis", "Job requirements extracted")


async def matching_node(state: CareerWorkflowState) -> dict[str, Any]:
    async def operation() -> dict[str, Any]:
        return await mcp_client.call_tool("calculate_resume_match", {
            "resume_id": state["resume_id"], "job_id": state["job_id"],
            "owner_user_id": state["owner_user_id"]
        })

    return await _run_agent("matching", operation, "match_report", "Transparent match calculated")


async def skill_gap_node(state: CareerWorkflowState) -> dict[str, Any]:
    async def operation() -> dict[str, Any]:
        return await mcp_client.call_tool("identify_skill_gaps", {
            "resume_id": state["resume_id"], "job_id": state["job_id"],
            "owner_user_id": state["owner_user_id"]
        })

    return await _run_agent("skill_gap", operation, "skill_gap_report", "Learning roadmap prepared")


async def job_search_node(state: CareerWorkflowState) -> dict[str, Any]:
    async def operation() -> dict[str, Any]:
        return await mcp_client.call_tool("search_jobs", {
            "query": state.get("request", ""), "resume_id": state.get("resume_id"),
            "owner_user_id": state["owner_user_id"]
        })

    return await _run_agent("job_search", operation, "search_results", "Saved jobs ranked")
