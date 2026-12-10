"""Optional Gemini enhancements with deterministic, source-preserving fallbacks."""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, Field

from app.config import settings
from app.services.career_generation import (
    generate_cover_letter_content,
    generate_interview_questions,
    generate_resume_content,
)
from app.services.resume_parser import analyze_resume


class ResumeEnhancement(BaseModel):
    professional_summary: str = Field(description="Two concise sentences; only facts explicit in the source resume")


class InterviewEnhancement(BaseModel):
    questions: list[str] = Field(description="Role-specific interview questions; do not presume candidate experience")


def _llm(schema: type[BaseModel]):
    if not settings.google_api_key or not settings.google_api_key.get_secret_value().strip():
        return None
    try:
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=settings.career_generation_model,
            google_api_key=settings.google_api_key.get_secret_value(),
            temperature=0,
        ).with_structured_output(schema)
    except Exception:
        return None


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\b\d+(?:[.,]\d+)?%?\b", text))


def _validated_summary(candidate: str, resume_text: str) -> bool:
    source = resume_text.casefold()
    candidate_folded = candidate.casefold()
    facts = analyze_resume(resume_text)
    # Skills are a useful measurable guard. Numeric claims and named technical terms
    # must also occur in the original text.
    if not set(_numbers(candidate)).issubset(_numbers(resume_text)):
        return False
    skills = {skill.casefold() for skill in facts["skills"]}
    mentioned = {skill for skill in skills if skill in candidate_folded}
    if any(skill not in source for skill in mentioned):
        return False
    # Block unsupported named entities/technologies by requiring content words to
    # be represented in resume or the role-neutral connective vocabulary.
    tokens = re.findall(r"[A-Za-z][A-Za-z+#.\-]{2,}", candidate)
    allowed = {"career", "candidate", "with", "across", "using", "delivering", "building", "supporting", "working", "seeking", "role", "and", "the", "for", "in", "to", "of", "a", "an", "on", "as", "by", "from", "that", "who", "which", "while", "including", "developing", "applying", "collaborating", "leading", "improving", "creating", "managing", "designing", "implementing", "analysis", "results", "solutions", "teams", "projects", "systems", "data", "skills", "experience"}
    return all(token.casefold() in source or token.casefold() in allowed for token in tokens)


def generate_resume_with_ai(resume_text: str, job: dict[str, Any]) -> tuple[dict[str, Any], str]:
    content = generate_resume_content(resume_text, job)
    chain = _llm(ResumeEnhancement)
    if chain is None:
        return content, "deterministic"
    try:
        result = chain.invoke(
            "Write a two-sentence professional summary for this target role. Use only explicit facts in the resume. "
            "Do not invent metrics, employers, education, skills, or achievements.\n"
            f"Target role: {job.get('title', '')}\nResume source:\n{resume_text[:14000]}"
        )
        if not _validated_summary(result.professional_summary, resume_text):
            return content, "deterministic"
        content["professional_summary"] = result.professional_summary.strip()
        content["source_policy"] = "Resume sections copied from source; generated summary passed source fact checks."
        return content, "gemini"
    except Exception:
        return content, "deterministic"


def generate_cover_letter_with_ai(resume_text: str, job: dict[str, Any]) -> tuple[dict[str, Any], str]:
    # Cover letter claims remain extracted evidence and role metadata, avoiding
    # unsupported model-authored accomplishments.
    return generate_cover_letter_content(resume_text, job), "deterministic"


def generate_interview_with_ai(resume_text: str, job: dict[str, Any], count: int) -> tuple[list[dict[str, str]], str]:
    questions = generate_interview_questions(resume_text, job, count)
    chain = _llm(InterviewEnhancement)
    if chain is None:
        return questions, "deterministic"
    try:
        result = chain.invoke(
            f"Write exactly {min(count, len(questions))} concise interview questions for the target role. "
            "Do not assume candidate experience; questions only, no answers.\n"
            f"Role: {job.get('title', '')}\nRequirements: {job.get('required_skills', [])}\n"
            f"Resume facts:\n{resume_text[:8000]}"
        )
        if len(result.questions) != len(questions):
            return questions, "deterministic"
        for question, text in zip(questions, result.questions):
            if len(text.strip()) < 12 or _numbers(text) - _numbers(resume_text + str(job.get("description", ""))):
                return questions, "deterministic"
            question["question"] = text.strip()
        return questions, "gemini"
    except Exception:
        return questions, "deterministic"
