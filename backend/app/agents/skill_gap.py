"""Prioritize detected missing requirements into a practical learning plan."""

RESOURCE_BY_SKILL = {
    "Python": "Python official tutorial",
    "SQL": "PostgreSQL tutorial and exercises",
    "FastAPI": "FastAPI official tutorial",
    "Machine Learning": "scikit-learn user guide and practice datasets",
    "Generative AI": "Build a small grounded Q&A application and evaluate its outputs",
    "Docker": "Docker getting-started guide and a local container exercise",
}


class SkillGapAgent:
    """Turn the matcher's missing-skill list into ordered, evidence-linked next steps."""

    def run(self, job_analysis: dict, match_report: dict) -> dict[str, object]:
        required = set(job_analysis.get("required_skills", []))
        gaps = [skill for skill in match_report.get("missing_skills", []) if skill in required]
        return {
            "missing_skills": gaps,
            "roadmap": [
                {
                    "skill": skill,
                    "priority": "high" if index < 3 else "next",
                    "suggested_resource": RESOURCE_BY_SKILL.get(skill, f"Choose a reputable course or official documentation for {skill}"),
                    "practice": f"Complete one small project demonstrating {skill}, then add it to your resume only when accurate.",
                }
                for index, skill in enumerate(gaps)
            ],
            "basis": "Only skills detected in the job description and missing from the resume's extracted skill list are included.",
        }
