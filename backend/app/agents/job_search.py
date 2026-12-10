"""Rank locally saved jobs against a query and optional resume profile."""

import re

from app.services.job_analysis import _skills_in


class JobSearchAgent:
    """Search the app's saved job catalog; it does not scrape external websites."""

    def run(self, jobs: list[dict], query: str, resume_skills: list[str] | None = None) -> list[dict]:
        query_terms = set(_skills_in(query))
        resume_terms = set(resume_skills or [])
        query_words = {
            word for word in re.findall(r"[a-z0-9+#.]+", query.casefold())
            if word not in {"find", "search", "jobs", "job", "for", "me", "with", "matching", "my"}
        }
        ranked = []
        for job in jobs:
            analysis = job.get("analysis") or {}
            required = set(analysis.get("required_skills", []))
            preferred = set(analysis.get("preferred_skills", []))
            user_terms = query_terms | resume_terms
            hits = sorted(required & user_terms)
            preferred_hits = sorted(preferred & user_terms)
            title_words = set(re.findall(r"[a-z0-9+#.]+", job.get("title", "").casefold()))
            title_hits = sorted(query_words & title_words)
            denominator = max(len(required), 1)
            score = round(min(100, 100 * (len(hits) + 0.5 * len(preferred_hits)) / denominator + 20 * bool(title_hits)))
            if (not user_terms and not query_words) or score > 0:
                ranked.append({
                    "id": job["id"], "title": job["title"], "company": job.get("company"),
                    "location": job.get("location"), "match_score": score,
                    "matching_skills": hits + preferred_hits, "title_matches": title_hits,
                })
        return sorted(ranked, key=lambda item: (-item["match_score"], item["title"].casefold()))[:20]
