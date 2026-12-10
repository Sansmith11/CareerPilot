"""Safe PDF/DOCX text extraction and conservative resume section analysis."""

from __future__ import annotations

import io
import re
import zipfile

from docx import Document
from pypdf import PdfReader

SUPPORTED_EXTENSIONS = {".pdf", ".docx"}
SKILL_TERMS = [
    "Python", "Java", "JavaScript", "TypeScript", "C++", "C#", "SQL", "PostgreSQL", "MySQL",
    "MongoDB", "Redis", "AWS", "Azure", "GCP", "Docker", "Kubernetes", "Git", "Linux",
    "FastAPI", "Django", "Flask", "React", "Node.js", "REST API", "GraphQL", "HTML", "CSS",
    "Machine Learning", "Deep Learning", "NLP", "Natural Language Processing", "Generative AI",
    "LLM", "LangChain", "LangGraph", "RAG", "PyTorch", "TensorFlow", " scikit-learn",
    "Pandas", "NumPy", "Spark", "Tableau", "Power BI", "Excel", "Agile", " CI/CD",
]
SECTION_ALIASES = {
    "education": ("education", "academic background", "qualifications"),
    "experience": ("experience", "employment", "work history", "professional experience"),
    "projects": ("projects", "selected projects", "personal projects"),
    "certifications": ("certifications", "certificates", "licenses"),
}
HEADING = re.compile(r"^\s*([A-Za-z][A-Za-z /&-]{1,48})\s*:?[ \t]*$")


def extract_pdf(data: bytes) -> str:
    """Extract text from a PDF, rejecting encrypted and text-empty documents."""
    reader = PdfReader(io.BytesIO(data), strict=True)
    if reader.is_encrypted:
        raise ValueError("Password-protected PDFs are not supported")
    pages = [page.extract_text() or "" for page in reader.pages]
    return clean_text("\n".join(pages))


def extract_docx(data: bytes) -> str:
    """Extract paragraphs and table cell text from a DOCX document."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if "word/document.xml" not in archive.namelist():
            raise ValueError("The DOCX file is missing its document content")
    document = Document(io.BytesIO(data))
    parts = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
    parts.extend(cell.text for table in document.tables for row in table.rows for cell in row.cells if cell.text.strip())
    return clean_text("\n".join(parts))


def clean_text(text: str) -> str:
    """Normalize whitespace while preserving line boundaries for sections."""
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.replace("\x00", "").splitlines()]
    return "\n".join(line for line in lines if line).strip()


def extract_resume_text(filename: str, data: bytes) -> str:
    """Dispatch to a parser based on extension and verify a useful text result."""
    extension = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if extension == "pdf":
        if not data.startswith(b"%PDF-"):
            raise ValueError("File content does not match a PDF document")
        extracted = extract_pdf(data)
    elif extension == "docx":
        if not data.startswith(b"PK"):
            raise ValueError("File content does not match a DOCX document")
        extracted = extract_docx(data)
    else:
        raise ValueError("Only PDF and DOCX resumes are supported")
    if not extracted:
        raise ValueError("No readable text was found. Scanned PDFs need OCR, which is not included in Phase 2.")
    return extracted


def analyze_resume(text: str) -> dict[str, object]:
    """Return transparent keyword and section extraction without inventing facts."""
    normalized = text.casefold()
    skills = []
    for term in SKILL_TERMS:
        label = term.strip()
        if label and re.search(rf"(?<![\w+#.]){re.escape(label.casefold())}(?![\w+#])", normalized):
            if label not in skills:
                skills.append(label)

    sections: dict[str, list[str]] = {key: [] for key in SECTION_ALIASES}
    active: str | None = None
    for line in text.splitlines():
        candidate = HEADING.match(line)
        heading = candidate.group(1).strip().casefold() if candidate else ""
        matched = next((key for key, aliases in SECTION_ALIASES.items() if heading in aliases), None)
        if matched:
            active = matched
        elif candidate and heading:
            active = None
        elif active and line.strip():
            sections[active].append(line.strip())

    return {
        "skills": skills,
        "education": sections["education"],
        "experience": sections["experience"],
        "projects": sections["projects"],
        "certifications": sections["certifications"],
        "word_count": len(re.findall(r"\b[\w+#.]+\b", text)),
    }
