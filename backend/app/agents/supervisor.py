"""Supervisor intent classification and deterministic workflow planning."""

from app.services.resume_parser import SKILL_TERMS


class SupervisorAgent:
    """Choose the smallest workflow that can satisfy a career request."""

    def plan(self, request: str, resume_id: int | None, job_id: int | None) -> dict[str, object]:
        text = request.casefold()
        if ("search" in text and "job" in text) or "discover jobs" in text or (
            "find" in text and "job" in text
        ):
            intent = "job_search"
            plan = (["resume_analysis"] if resume_id else []) + ["job_search"]
            has_query = any(term.strip().casefold() in text for term in SKILL_TERMS) or any(
                term in text for term in ("engineer", "developer", "analyst", "scientist", "designer", "manager")
            )
            if not resume_id and not has_query:
                return self._invalid("Job search needs a resume_id or a clear role/skill query.")
        elif any(term in text for term in ("skill gap", "missing skill", "learning roadmap")):
            if not resume_id or not job_id:
                return self._invalid("Skill gap analysis requires both resume_id and job_id.")
            intent, plan = "skill_gap", ["resume_analysis", "job_analysis", "matching", "skill_gap"]
        elif job_id and resume_id:
            intent, plan = "match", ["resume_analysis", "job_analysis", "matching"]
        elif resume_id and (not job_id or "resume" in text):
            intent, plan = "resume_analysis", ["resume_analysis"]
        elif job_id:
            intent, plan = "job_analysis", ["job_analysis"]
        else:
            return self._invalid("Provide a resume_id, a job_id, or a clear saved-job search request.")
        return {"intent": intent, "plan": plan, "workflow_status": "planned", "errors": []}

    @staticmethod
    def _invalid(message: str) -> dict[str, object]:
        return {"intent": "unsupported", "plan": [], "workflow_status": "failed", "errors": [message]}
