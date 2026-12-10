"""Tests for skill-gap roadmaps and saved-job ranking agents."""

from app.agents.job_search import JobSearchAgent
from app.agents.skill_gap import SkillGapAgent


def test_skill_gap_is_derived_from_missing_required_skills() -> None:
    report = SkillGapAgent().run(
        {"required_skills": ["Python", "SQL"], "preferred_skills": ["Docker"]},
        {"missing_skills": ["SQL", "Docker"]},
    )
    assert [item["skill"] for item in report["roadmap"]] == ["SQL"]
    assert report["roadmap"][0]["priority"] == "high"


def test_job_search_ranks_only_matching_saved_jobs() -> None:
    results = JobSearchAgent().run(
        [
            {"id": 1, "title": "Python Engineer", "analysis": {"required_skills": ["Python"]}},
            {"id": 2, "title": "Product Designer", "analysis": {"required_skills": ["Figma"]}},
        ],
        "Find Python jobs",
    )
    assert len(results) == 1
    assert results[0]["id"] == 1
    assert results[0]["match_score"] == 100
