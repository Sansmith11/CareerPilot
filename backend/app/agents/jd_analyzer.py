"""Job description analysis agent backed by the Phase 3 extractor."""

from app.services.job_analysis import analyze_job_description


class JobDescriptionAnalyzerAgent:
    """Extract role requirements and evidence from a saved job description."""

    def run(self, description: str, title: str, company: str | None, location: str | None) -> dict[str, object]:
        return analyze_job_description(description, title=title, company=company, location=location)
