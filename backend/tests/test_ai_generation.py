"""Tests for factual guards and downloadable document rendering."""

from app.services.ai_generation import _validated_summary, generate_cover_letter_with_ai
from app.services.document_renderer import render_cover_letter, render_resume


def test_summary_guard_rejects_unsupported_metrics_and_terms():
    resume = "Python developer. Built internal data pipeline."
    assert _validated_summary("Python developer who built an internal data pipeline.", resume)
    assert not _validated_summary("Python developer who improved results by 40%.", resume)
    assert not _validated_summary("Expert in Kubernetes and Python.", resume)


def test_deterministic_cover_letter_is_available_without_model(monkeypatch):
    monkeypatch.setattr("app.services.ai_generation._llm", lambda schema: None)
    content, provider = generate_cover_letter_with_ai(
        "Experience\nPython developer.\nProjects\nBuilt a Python data pipeline.",
        {"title": "Backend Engineer", "company": "ExampleCo", "required_skills": ["Python"]},
    )
    assert provider == "deterministic"
    assert "Backend Engineer" in content["cover_letter"]
    assert "Built a Python data pipeline." in content["cover_letter"]


def test_resume_renderer_creates_docx_and_pdf():
    content = {
        "target_role": "Engineer",
        "professional_summary": "Python developer",
        "skills": ["Python"],
        "experience": ["Built a service"],
        "projects": [],
        "education": [],
        "certifications": [],
    }
    docx, docx_type, ext = render_resume(content, "docx")
    pdf, pdf_type, pdf_ext = render_resume(content, "pdf")
    assert docx.startswith(b"PK") and ext == "docx" and "wordprocessingml" in docx_type
    assert pdf.startswith(b"%PDF") and pdf_ext == "pdf" and pdf_type == "application/pdf"


def test_cover_letter_renderer_creates_files():
    content = {"cover_letter": "Dear Team,\n\nThank you."}
    docx, _, _ = render_cover_letter(content, "docx", "Draft")
    pdf, _, _ = render_cover_letter(content, "pdf", "Draft")
    assert docx.startswith(b"PK")
    assert pdf.startswith(b"%PDF")
