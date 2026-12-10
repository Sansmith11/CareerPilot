"""Deterministic job description extraction and explainable resume matching."""

import re

from app.services.resume_parser import SKILL_TERMS

PREFERRED_MARKERS = ("preferred", "nice to have", "nice-to-have", "bonus", "desirable")
REQUIRED_MARKERS = ("required", "must have", "must-have", "minimum qualification", "basic qualification")
RESPONSIBILITY_MARKERS = ("responsibilit", "what you will do", "what you'll do", "duties")
DEGREE_MARKERS = ("bachelor", "master", "ph.d", "phd", "degree", "diploma")
EXPERIENCE_PATTERN = re.compile(r"\b(?:\d+\+?\s+years?\b[^\n.;]*|(?:minimum|at least)\s+\d+\s+years?\b[^\n.;]*)", re.I)


def _skills_in(text: str) -> list[str]:
    found = []
    folded = text.casefold()
    for term in SKILL_TERMS:
        label = term.strip()
        if label and re.search(rf"(?<![\w+#.]){re.escape(label.casefold())}(?![\w+#])", folded):
            if label not in found:
                found.append(label)
    return found


def analyze_job_description(
    description: str, *, title: str = "Untitled role", company: str | None = None, location: str | None = None
) -> dict[str, object]:
    """Extract job fields and label skill mentions using surrounding line cues."""
    fragments = [
        sentence
        for paragraph in description.splitlines()
        for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", paragraph)
    ]
    lines = [line.strip(" \t-*•") for line in fragments if line.strip()]
    all_skills = _skills_in(description)
    required: list[str] = []
    preferred: list[str] = []
    responsibilities: list[str] = []
    education: list[str] = []
    explicit_required = False
    required_context = False
    preferred_context = False
    in_responsibilities = False

    for line in lines:
        folded = line.casefold()
        preferred_line = any(marker in folded for marker in PREFERRED_MARKERS)
        required_line = any(marker in folded for marker in REQUIRED_MARKERS)
        if len(line) < 100 and preferred_line:
            preferred_context, required_context = True, False
        elif len(line) < 100 and (
            required_line or re.match(r"^(requirements|qualifications|what you bring|about you)\b", folded)
        ):
            explicit_required = True
            required_context, preferred_context = True, False
        if any(marker in folded for marker in RESPONSIBILITY_MARKERS) and len(line) < 100:
            in_responsibilities = True
            required_context, preferred_context = False, False
            continue
        if len(line) < 100 and re.match(
            r"^(responsibilities|education|benefits|about us|what we offer|what you will do|what you'll do)\b",
            folded,
        ):
            in_responsibilities = False
            required_context, preferred_context = False, False
        line_skills = _skills_in(line)
        target = preferred if (preferred_line or preferred_context) else (
            required if (required_line or required_context) else None
        )
        if target is not None:
            for skill in line_skills:
                if skill not in target:
                    target.append(skill)
        if in_responsibilities and len(line) > 20 and not any(marker in folded for marker in RESPONSIBILITY_MARKERS):
            responsibilities.append(line)
        if any(marker in folded for marker in DEGREE_MARKERS):
            education.append(line)

    # If the description has no explicit required skill list, treat detected non-preferred
    # mentions as inferred requirements and disclose that heuristic in the response.
    if not explicit_required:
        required = [skill for skill in all_skills if skill not in preferred]
        note = "No explicit requirements heading was detected; non-preferred detected skills are treated as inferred requirements."
    elif not required:
        required = [skill for skill in all_skills if skill not in preferred]
        note = "No skill terms were found in an explicit requirements section; non-preferred detected skills elsewhere are treated as inferred requirements."
    else:
        required = list(dict.fromkeys(required))
        note = "Required and preferred labels are inferred from nearby headings and phrases; review them before relying on this extraction."

    experience = list(dict.fromkeys(match.group(0).strip() for match in EXPERIENCE_PATTERN.finditer(description)))
    return {
        "title": title,
        "company": company,
        "location": location,
        "required_skills": required,
        "preferred_skills": preferred,
        "detected_skills": all_skills,
        "experience_requirements": experience,
        "education_requirements": list(dict.fromkeys(education)),
        "responsibilities": responsibilities,
        "keywords": all_skills,
        "classification_note": note,
    }


def calculate_resume_match(resume_text: str, resume_analysis: dict, job_analysis: dict) -> dict[str, object]:
    """Compute a 60/25/15 evidence score; never represent it as an ATS score."""
    required = list(job_analysis.get("required_skills") or job_analysis.get("detected_skills") or [])
    preferred = set(job_analysis.get("preferred_skills") or [])
    required = [skill for skill in required if skill not in preferred]
    resume_skills = set(resume_analysis.get("skills") or _skills_in(resume_text))
    matching = [skill for skill in required if skill in resume_skills]
    missing = [skill for skill in required if skill not in resume_skills]

    experience_text = " ".join(resume_analysis.get("experience") or []).casefold()
    project_text = " ".join(resume_analysis.get("projects") or []).casefold()
    denominator = len(required)
    skill_score = round(100 * len(matching) / denominator) if denominator else 0
    experience_score = round(100 * sum(skill.casefold() in experience_text for skill in required) / denominator) if denominator else 0
    project_score = round(100 * sum(skill.casefold() in project_text for skill in required) / denominator) if denominator else 0
    overall = round(skill_score * 0.60 + experience_score * 0.25 + project_score * 0.15)

    return {
        "match_score": overall,
        "matching_skills": matching,
        "missing_skills": missing,
        "breakdown": {
            "skill_coverage": skill_score,
            "experience_evidence": experience_score,
            "project_evidence": project_score,
        },
        "methodology": "Overall = 60% required-skill coverage + 25% required-skill mentions in the resume's experience section + 15% mentions in its projects section. Each component is the percentage of detected required skills evidenced in that source.",
        "limitations": [
            "This is a transparent text-overlap estimate, not an employer ATS score or hiring probability.",
            "It does not validate skill proficiency, years of experience, education equivalence, or context.",
            "Results depend on the deterministic skill vocabulary and section headings; manually review the extracted job requirements.",
        ],
    }
