"""Resume analysis agent backed by the validated Phase 2 parser."""

from app.services.resume_parser import analyze_resume


class ResumeAnalysisAgent:
    """Extract structured evidence from already-ingested resume text."""

    def run(self, text: str) -> dict[str, object]:
        return analyze_resume(text)
