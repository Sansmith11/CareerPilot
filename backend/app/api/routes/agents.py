"""Run and inspect checkpointed multi-agent workflows."""

from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from langgraph.types import Command
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.db.session import get_db_session
from app.models.job import Job
from app.models.resume import Resume
from app.models.user import User
from app.schemas.agent import AgentRunRequest, AgentRunResponse, AgentStatusResponse

router = APIRouter(prefix="/agents", tags=["agents"])


def _pending_review(payload: dict) -> dict | None:
    interruptions = payload.get("__interrupt__", [])
    if not interruptions:
        return None
    value = interruptions[0].value
    return value if isinstance(value, dict) else {"message": str(value)}


def _run_response(thread_id: str, result: dict) -> AgentRunResponse:
    pending = _pending_review(result)
    return AgentRunResponse(
        thread_id=thread_id,
        status="interrupted" if pending else result.get("workflow_status", "completed"),
        intent=result.get("intent"),
        plan=result.get("plan", pending.get("steps", []) if pending else []),
        history=result.get("history", []),
        errors=result.get("errors", []),
        pending_review=pending,
        result={key: result[key] for key in (
            "resume_analysis", "job_analysis", "match_report", "skill_gap_report", "search_results"
        ) if key in result},
    )


@router.post("/run", response_model=AgentRunResponse)
async def run_agents(
    payload: AgentRunRequest, request: Request,
    user: User = Depends(get_current_user), session: AsyncSession = Depends(get_db_session),
) -> AgentRunResponse:
    """Start a career workflow or resume one after its plan review interrupt."""
    workflow = getattr(request.app.state, "agent_graph", None)
    if workflow is None:
        raise HTTPException(status_code=503, detail="Agent workflow is not initialized")

    if payload.resume_id is not None and await session.scalar(
        select(Resume.id).where(Resume.id == payload.resume_id, Resume.owner_id == user.id)
    ) is None:
        raise HTTPException(status_code=404, detail="Resume not found")
    if payload.job_id is not None and await session.scalar(
        select(Job.id).where(Job.id == payload.job_id, Job.owner_id == user.id)
    ) is None:
        raise HTTPException(status_code=404, detail="Job not found")

    if payload.thread_id:
        thread_id = payload.thread_id
        config = {"configurable": {"thread_id": thread_id}}
        snapshot = await workflow.aget_state(config)
        if snapshot.values.get("owner_user_id") != user.id:
            raise HTTPException(status_code=404, detail="Workflow thread not found")
        pending = [interrupt for task in snapshot.tasks for interrupt in task.interrupts]
        if not pending:
            raise HTTPException(status_code=409, detail="Workflow thread has no pending plan review")
        result = await workflow.ainvoke(
            Command(resume={"approved": payload.resume_approved}),
            config=config,
        )
    else:
        thread_id = str(uuid4())
        state = {
            "request": payload.request.strip(),
            "resume_id": payload.resume_id,
            "job_id": payload.job_id,
            "thread_id": thread_id,
            "owner_user_id": user.id,
            "require_plan_approval": payload.require_plan_approval,
        }
        result = await workflow.ainvoke(state, config={"configurable": {"thread_id": thread_id}})
    return _run_response(thread_id, result)


@router.get("/status/{thread_id}", response_model=AgentStatusResponse)
async def get_agent_status(
    thread_id: str, request: Request, user: User = Depends(get_current_user)
) -> AgentStatusResponse:
    """Read the latest checkpoint, execution history, and pending plan review."""
    workflow = getattr(request.app.state, "agent_graph", None)
    if workflow is None:
        raise HTTPException(status_code=503, detail="Agent workflow is not initialized")
    snapshot = await workflow.aget_state({"configurable": {"thread_id": thread_id}})
    if not snapshot.values and not snapshot.tasks:
        raise HTTPException(status_code=404, detail="Workflow thread not found")
    if snapshot.values.get("owner_user_id") != user.id:
        raise HTTPException(status_code=404, detail="Workflow thread not found")
    interrupts = [interrupt.value for task in snapshot.tasks for interrupt in task.interrupts]
    pending = interrupts[0] if interrupts else None
    values = dict(snapshot.values)
    return AgentStatusResponse(
        thread_id=thread_id,
        status="interrupted" if pending else values.get("workflow_status", "running" if snapshot.next else "completed"),
        intent=values.get("intent"),
        plan=values.get("plan", pending.get("steps", []) if pending else []),
        history=values.get("history", []),
        errors=values.get("errors", []),
        pending_review=pending,
        result={key: values[key] for key in (
            "resume_analysis", "job_analysis", "match_report", "skill_gap_report", "search_results"
        ) if key in values},
    )
