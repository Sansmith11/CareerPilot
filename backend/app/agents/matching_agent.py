"""Resume/job matching agent with a transparent score breakdown."""

from app.services.job_analysis import calculate_resume_match


class ResumeMatchingAgent:
    """Compare structured resume evidence with job requirement evidence."""

    def run(self, resume_text: str, resume_analysis: dict, job_analysis: dict) -> dict[str, object]:
        return calculate_resume_match(resume_text, resume_analysis, job_analysis)
