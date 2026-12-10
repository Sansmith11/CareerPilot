"""Agent workflow run and status API schemas."""

from typing import Any

from pydantic import BaseModel, Field, model_validator


class AgentRunRequest(BaseModel):
    request: str = Field(default="", max_length=1000)
    resume_id: int | None = Field(default=None, gt=0)
    job_id: int | None = Field(default=None, gt=0)
    thread_id: str | None = None
    require_plan_approval: bool = False
    resume_approved: bool | None = None

    @model_validator(mode="after")
    def validate_start_or_resume(self) -> "AgentRunRequest":
        if self.thread_id:
            if self.resume_approved is None:
                raise ValueError("resume_approved is required when resuming a thread")
        elif len(self.request.strip()) < 3:
            raise ValueError("request must contain at least 3 characters when starting a workflow")
        elif self.resume_approved is not None:
            raise ValueError("resume_approved requires an existing thread_id")
        return self


class AgentRunResponse(BaseModel):
    thread_id: str
    status: str
    intent: str | None = None
    plan: list[str] = Field(default_factory=list)
    history: list[dict[str, Any]] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    pending_review: dict[str, Any] | None = None
    result: dict[str, Any] = Field(default_factory=dict)


class AgentStatusResponse(AgentRunResponse):
    pass
