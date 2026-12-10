"""Render generated career content into downloadable DOCX or PDF files."""

from __future__ import annotations

from html import escape
from io import BytesIO
from typing import Any

from docx import Document
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


def _pdf_text(value: str) -> str:
    """Keep standard built-in PDF fonts safe for extracted Unicode text."""
    return value.encode("cp1252", errors="replace").decode("cp1252")


def _resume_sections(content: dict[str, Any]) -> list[tuple[str, list[str]]]:
    return [
        ("Professional Summary", [str(content.get("summary") or content.get("professional_summary", ""))]),
        ("Skills", list(content.get("skills", []))),
        ("Experience", list(content.get("experience", []))),
        ("Projects", list(content.get("projects", []))),
        ("Education", list(content.get("education", []))),
        ("Certifications", list(content.get("certifications", []))),
    ]


def render_resume(content: dict[str, Any], format: str) -> tuple[bytes, str, str]:
    """Render a tailored resume and return bytes, content type, and extension."""
    title = str(content.get("target_role", "Tailored Resume"))
    sections = _resume_sections(content)
    if format == "docx":
        document = Document()
        document.add_heading(title, level=0)
        for heading, items in sections:
            if not any(item.strip() for item in items):
                continue
            document.add_heading(heading, level=1)
            if heading == "Skills":
                document.add_paragraph(", ".join(items))
            else:
                for item in items:
                    if item.strip():
                        document.add_paragraph(item, style="List Bullet" if heading in {"Experience", "Projects"} else None)
        stream = BytesIO()
        document.save(stream)
        return stream.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx"
    if format != "pdf":
        raise ValueError("format must be pdf or docx")

    stream = BytesIO()
    doc = SimpleDocTemplate(stream, pagesize=letter, rightMargin=0.7 * inch, leftMargin=0.7 * inch,
                            topMargin=0.65 * inch, bottomMargin=0.65 * inch)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("ResumeTitle", parent=styles["Title"], textColor=colors.HexColor("#17324D"), alignment=TA_LEFT)
    body_style = ParagraphStyle("ResumeBody", parent=styles["BodyText"], spaceAfter=5, leading=14)
    story: list[Any] = [Paragraph(escape(_pdf_text(title)), title_style), Spacer(1, 10)]
    for heading, items in sections:
        clean_items = [item.strip() for item in items if item.strip()]
        if not clean_items:
            continue
        story.extend([Paragraph(escape(heading), styles["Heading2"]), Spacer(1, 3)])
        if heading == "Skills":
            story.append(Paragraph(escape(_pdf_text(", ".join(clean_items))), body_style))
        else:
            for item in clean_items:
                story.append(Paragraph(f"- {escape(_pdf_text(item))}", body_style))
    doc.build(story)
    return stream.getvalue(), "application/pdf", "pdf"


def render_cover_letter(content: dict[str, Any], format: str, title: str) -> tuple[bytes, str, str]:
    """Render a generated cover letter into DOCX or PDF."""
    letter_text = str(content.get("cover_letter", ""))
    if format == "docx":
        document = Document()
        document.add_heading(title, level=0)
        for paragraph in letter_text.split("\n\n"):
            if paragraph.strip():
                document.add_paragraph(paragraph.strip())
        stream = BytesIO()
        document.save(stream)
        return stream.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx"
    if format != "pdf":
        raise ValueError("format must be pdf or docx")
    stream = BytesIO()
    doc = SimpleDocTemplate(stream, pagesize=letter, rightMargin=0.8 * inch, leftMargin=0.8 * inch,
                            topMargin=0.8 * inch, bottomMargin=0.8 * inch)
    styles = getSampleStyleSheet()
    body = ParagraphStyle("LetterBody", parent=styles["BodyText"], leading=15, spaceAfter=12)
    story = [Paragraph(escape(_pdf_text(paragraph)), body) for paragraph in letter_text.split("\n\n") if paragraph.strip()]
    doc.build(story)
    return stream.getvalue(), "application/pdf", "pdf"
