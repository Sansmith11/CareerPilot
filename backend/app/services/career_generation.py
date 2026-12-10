"""Factual, source-preserving career document and interview preparation helpers."""

from app.services.job_analysis import calculate_resume_match
from app.services.resume_parser import analyze_resume


def generate_resume_content(resume_text: str, job_analysis: dict) -> dict[str, object]:
    """Reorder extracted resume evidence for a role without adding claims."""
    profile = analyze_resume(resume_text)
    required = set(job_analysis.get("required_skills", []))
    skills = profile["skills"]
    relevant_skills = [skill for skill in skills if skill in required]
    other_skills = [skill for skill in skills if skill not in required]
    return {
        "target_role": job_analysis.get("title", "Untitled role"),
        "professional_summary": "No new summary generated. Add a summary only after reviewing it for factual accuracy.",
        "skills": relevant_skills + other_skills,
        "experience": profile["experience"],
        "projects": profile["projects"],
        "education": profile["education"],
        "certifications": profile["certifications"],
        "source_policy": "Sections are copied from extracted resume text; detected skills are reordered, never added.",
    }


def generate_cover_letter_content(resume_text: str, job_analysis: dict) -> dict[str, str | list[str]]:
    """Create a review-ready cover letter draft grounded in resume excerpts."""
    profile = analyze_resume(resume_text)
    match = calculate_resume_match(resume_text, profile, job_analysis)
    evidence = []
    for section in ("experience", "projects"):
        for line in profile[section]:
            if any(skill.casefold() in line.casefold() for skill in match["matching_skills"]):
                evidence.append(line)
    evidence = evidence[:3]
    company = job_analysis.get("company") or "the team"
    title = job_analysis.get("title") or "this position"
    skills = ", ".join(match["matching_skills"]) if match["matching_skills"] else "the relevant skills listed in my resume"
    experience_sentence = " ".join(evidence) if evidence else "Please select a specific, accurate accomplishment from my resume before sending."
    draft = (
        f"Dear Hiring Team,\n\nI am interested in the {title} role at {company}. "
        f"My resume lists {skills}. Relevant resume evidence: {experience_sentence}\n\n"
        "I would welcome the opportunity to discuss how my documented experience aligns with the role. "
        "Thank you for your consideration.\n\nSincerely,\n[Your name]"
    )
    return {"cover_letter": draft, "matching_skills": match["matching_skills"], "source_evidence": evidence}


def generate_interview_questions(resume_text: str, job_analysis: dict, count: int = 8) -> list[dict[str, str]]:
    """Create role-relevant prompts with guidance rather than fabricated personal answers."""
    profile = analyze_resume(resume_text)
    skills = job_analysis.get("required_skills", [])[:count]
    if not skills:
        skills = job_analysis.get("detected_skills", [])[:count]
    questions = []
    for skill in skills:
        resume_mentions = [
            line for section in ("experience", "projects") for line in profile[section]
            if skill.casefold() in line.casefold()
        ]
        questions.append({
            "category": "technical",
            "question": f"Describe how you used {skill} to solve a concrete problem.",
            "difficulty": "intermediate",
            "answer_guidance": "Use a real situation, explain your decisions and trade-offs, and state the measured result if your resume supports it.",
            "resume_evidence": " | ".join(resume_mentions[:2]) or "No matching experience/project text detected; prepare an honest explanation of your exposure.",
        })
    questions.append({
        "category": "HR",
        "question": f"Why are you interested in the {job_analysis.get('title') or 'role'} position?",
        "difficulty": "foundational",
        "answer_guidance": "Connect a real career goal to one responsibility in the job description; avoid claims that are not supported by your experience.",
        "resume_evidence": "Use your own motivation and examples.",
    })
    return questions[:count]
