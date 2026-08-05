"""
matcher.py
----------
Scores a job posting against the parsed resume and ranks results.
Score is 0-100. Pure local computation.
"""

from __future__ import annotations
from rapidfuzz import fuzz


def _title_score(resume_titles: list[str], job_title: str) -> float:
    if not resume_titles or not job_title:
        return 0.0
    best = max(fuzz.token_set_ratio(t, job_title) for t in resume_titles)
    return best  # 0-100


def _keyword_score(resume_keywords: list[str], job_text: str) -> float:
    if not resume_keywords or not job_text:
        return 0.0
    job_l = job_text.lower()
    hits = sum(1 for kw in resume_keywords if kw in job_l)
    # Normalise: hitting ~15 of your keywords already = strong match.
    return min(100.0, (hits / 15.0) * 100.0)


def score_job(resume: dict, job: dict, cfg: dict) -> float:
    """
    resume: output of resume_parser.parse_resume()
    job: {"title": str, "company": str, "description": str, ...}
    cfg: config["matching"]
    """
    tw = cfg.get("title_weight", 0.5)
    kw = cfg.get("keyword_weight", 0.5)
    total_w = tw + kw or 1.0

    title_s = _title_score(resume.get("titles", []), job.get("title", ""))
    text = f"{job.get('title','')} {job.get('description','')}"
    keyword_s = _keyword_score(resume.get("keywords", []), text)

    score = (title_s * tw + keyword_s * kw) / total_w
    return round(score, 1)


def rank_jobs(resume: dict, jobs: list[dict], cfg: dict) -> list[dict]:
    scored = []
    min_score = cfg.get("min_score", 45)
    for job in jobs:
        s = score_job(resume, job, cfg)
        job = {**job, "score": s}
        scored.append(job)
    scored.sort(key=lambda j: j["score"], reverse=True)
    return scored


def filter_matches(ranked: list[dict], cfg: dict) -> list[dict]:
    min_score = cfg.get("min_score", 45)
    return [j for j in ranked if j["score"] >= min_score]
