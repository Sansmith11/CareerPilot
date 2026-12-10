"""Unit tests for deterministic resume parsing and analysis."""

import io

import pytest
from docx import Document

from app.services.resume_parser import analyze_resume, extract_resume_text


def make_docx() -> bytes:
    document = Document()
    document.add_paragraph("Taylor Example")
    document.add_paragraph("Skills")
    document.add_paragraph("Python, SQL, FastAPI, PostgreSQL")
    document.add_paragraph("Experience")
    document.add_paragraph("Backend Engineer at Example Co, 2022-2025")
    document.add_paragraph("Projects")
    document.add_paragraph("CareerPilot: built a resume analysis API")
    document.add_paragraph("Education")
    document.add_paragraph("B.S. Computer Science")
    stream = io.BytesIO()
    document.save(stream)
    return stream.getvalue()


def test_docx_extraction_and_section_analysis() -> None:
    text = extract_resume_text("candidate.docx", make_docx())
    analysis = analyze_resume(text)
    assert "Taylor Example" in text
    assert {"Python", "SQL", "FastAPI", "PostgreSQL"}.issubset(set(analysis["skills"]))
    assert analysis["experience"] == ["Backend Engineer at Example Co, 2022-2025"]
    assert analysis["projects"] == ["CareerPilot: built a resume analysis API"]
    assert analysis["education"] == ["B.S. Computer Science"]
    assert analysis["word_count"] > 0


def test_rejects_extension_content_mismatch() -> None:
    with pytest.raises(ValueError, match="does not match"):
        extract_resume_text("candidate.pdf", b"not a PDF")


def test_rejects_unsupported_format() -> None:
    with pytest.raises(ValueError, match="Only PDF and DOCX"):
        extract_resume_text("candidate.txt", b"resume text")


def test_skill_detection_accepts_sentence_punctuation() -> None:
    assert analyze_resume("Python.")["skills"] == ["Python"]
