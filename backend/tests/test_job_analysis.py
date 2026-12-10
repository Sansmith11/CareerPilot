"""Unit tests for job description extraction and match scoring."""

from app.services.job_analysis import analyze_job_description, calculate_resume_match


def test_extracts_required_preferred_and_experience_fields() -> None:
    result = analyze_job_description(
        """Requirements:
        - 3+ years building APIs with Python and FastAPI
        - PostgreSQL experience
        Preferred Qualifications:
        - Kubernetes is a bonus
        Responsibilities:
        - Design and maintain backend services for customers
        - Build Java services for customer workflows
        Education:
        - Bachelor's degree in Computer Science
        """,
        title="Backend Engineer",
        company="Example",
    )
    assert result["title"] == "Backend Engineer"
    assert {"Python", "FastAPI", "PostgreSQL"}.issubset(set(result["required_skills"]))
    assert "Kubernetes" in result["preferred_skills"]
    assert "3+ years building APIs with Python and FastAPI" in result["experience_requirements"]
    assert result["responsibilities"] == [
        "Design and maintain backend services for customers",
        "Build Java services for customer workflows",
    ]
    assert "Java" not in result["required_skills"]
    assert any("Bachelor's degree" in item for item in result["education_requirements"])


def test_falls_back_to_detected_nonpreferred_skills() -> None:
    result = analyze_job_description("Build services with Python. Kubernetes is preferred.")
    assert result["required_skills"] == ["Python"]
    assert result["preferred_skills"] == ["Kubernetes"]
    assert "inferred requirements" in result["classification_note"]


def test_score_uses_disclosed_weighted_components() -> None:
    job = {"required_skills": ["Python", "FastAPI", "SQL"], "preferred_skills": []}
    resume = {
        "skills": ["Python", "FastAPI"],
        "experience": ["Used Python to build APIs"],
        "projects": ["Built a FastAPI demo"],
    }
    result = calculate_resume_match("", resume, job)
    assert result["matching_skills"] == ["Python", "FastAPI"]
    assert result["missing_skills"] == ["SQL"]
    assert result["breakdown"] == {
        "skill_coverage": 67,
        "experience_evidence": 33,
        "project_evidence": 33,
    }
    assert result["match_score"] == 53
    assert "not an employer ATS score" in result["limitations"][0]
