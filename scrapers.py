"""
scrapers.py
-----------
Job discovery for LinkedIn and Naukri using Playwright with a persistent,
human-logged-in browser session.

IMPORTANT / LEGAL NOTE
----------------------
Both LinkedIn and Naukri prohibit automated scraping in their Terms of
Service. This module is provided for personal, low-volume, educational use.
It deliberately:
  * reuses YOUR real logged-in session (no credential stuffing),
  * runs slowly with human-like pauses,
  * never mass-harvests data.
Selectors on these sites change often; treat the CSS selectors below as a
starting point you may need to update. Use responsibly and at your own risk.
"""

from __future__ import annotations
import time
import random
import json
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta


def _human_pause(a: float = 1.2, b: float = 3.0):
    time.sleep(random.uniform(a, b))


# ----------------------------------------------------------------------------
# LinkedIn
# ----------------------------------------------------------------------------
def search_linkedin(page, title: str, location: str,
                    posted_within_hours: int, max_results: int) -> list[dict]:
    """
    Returns a list of job dicts:
      {platform, title, company, location, url, description, easy_apply}
    Assumes `page` is already logged in to linkedin.com.
    """
    jobs = []
    # f_TPR=r<seconds> filters by posted time. 24h = 86400s.
    seconds = posted_within_hours * 3600
    params = {
        "keywords": title,
        "location": location,
        "f_TPR": f"r{seconds}",
        "sortBy": "DD",  # date descending (newest first)
    }
    url = "https://www.linkedin.com/jobs/search/?" + urllib.parse.urlencode(params)
    page.goto(url, wait_until="domcontentloaded")
    _human_pause(2, 4)

    # Scroll the results list to load more cards.
    try:
        cards = page.locator("div.job-card-container, li.jobs-search-results__list-item")
        seen_urls = set()
        for _ in range(6):
            count = cards.count()
            for i in range(count):
                if len(jobs) >= max_results:
                    break
                card = cards.nth(i)
                try:
                    card.scroll_into_view_if_needed(timeout=3000)
                    link = card.locator("a[href*='/jobs/view/']").first
                    href = link.get_attribute("href") or ""
                    href = href.split("?")[0]
                    if not href or href in seen_urls:
                        continue
                    seen_urls.add(href)
                    title_txt = (card.locator("a[href*='/jobs/view/']").first
                                 .inner_text().strip().split("\n")[0])
                    company = ""
                    try:
                        company = card.locator(
                            ".job-card-container__primary-description, "
                            ".artdeco-entity-lockup__subtitle"
                        ).first.inner_text().strip()
                    except Exception:
                        pass
                    easy = False
                    try:
                        easy = card.locator("text=Easy Apply").count() > 0
                    except Exception:
                        pass
                    jobs.append({
                        "platform": "linkedin",
                        "title": title_txt,
                        "company": company,
                        "location": location,
                        "url": ("https://www.linkedin.com" + href
                                if href.startswith("/") else href),
                        "description": "",
                        "easy_apply": easy,
                    })
                except Exception:
                    continue
            if len(jobs) >= max_results:
                break
            page.mouse.wheel(0, 1600)
            _human_pause(1.5, 3)
    except Exception as e:
        print(f"[linkedin] search issue for '{title}': {e}")

    # NOTE: We intentionally do NOT open each job page here to fetch its full
    # description — that was the slowest part of a run (one page load + pause
    # per job). Scoring works well from the title alone. Full descriptions are
    # fetched later, only for the top-ranked matches, via
    # enrich_descriptions() below. This makes discovery dramatically faster.
    return jobs


def enrich_descriptions(page, jobs: list[dict], limit: int) -> None:
    """Fetch full job descriptions for the first `limit` jobs (already ranked,
    so these are your best matches). Only LinkedIn/Naukri jobs need this;
    Remotive/RemoteOK already include descriptions from their API. Edits jobs
    in place. Safe & polite: one page load per job with a human-like pause."""
    fetched = 0
    for job in jobs:
        if fetched >= limit:
            break
        # API jobs already have descriptions; skip.
        if job.get("platform") in ("remotive", "remoteok"):
            continue
        if job.get("description"):
            continue
        url = job.get("url", "")
        if not url:
            continue
        try:
            page.goto(url, wait_until="domcontentloaded")
            _human_pause(1.2, 2.5)
            desc = page.locator(
                "div.jobs-description__content, #job-details, "
                "div.show-more-less-html__markup, "          # linkedin
                "section.job-desc, div.styles_JDC__dang-inner-html__h0K4t, "
                "div.dang-inner-html"                          # naukri
            ).first
            job["description"] = desc.inner_text().strip()[:6000]
            fetched += 1
        except Exception:
            continue


# ----------------------------------------------------------------------------
# Naukri
# ----------------------------------------------------------------------------
def search_naukri(page, title: str, location: str,
                  posted_within_hours: int, max_results: int) -> list[dict]:
    jobs = []
    # Naukri URL pattern: /software-engineer-jobs-in-india
    slug_title = title.lower().replace(" ", "-")
    slug_loc = location.lower().replace(" ", "-")
    # jobAge=1 -> posted in last 1 day
    job_age = max(1, round(posted_within_hours / 24))
    url = (f"https://www.naukri.com/{slug_title}-jobs-in-{slug_loc}"
           f"?jobAge={job_age}")
    page.goto(url, wait_until="domcontentloaded")
    _human_pause(2, 4)

    try:
        cards = page.locator("div.srp-jobtuple-wrapper, article.jobTuple")
        for _ in range(6):
            count = cards.count()
            for i in range(count):
                if len(jobs) >= max_results:
                    break
                card = cards.nth(i)
                try:
                    link = card.locator("a.title").first
                    href = link.get_attribute("href") or ""
                    if not href:
                        continue
                    title_txt = link.inner_text().strip()
                    company = ""
                    try:
                        company = card.locator("a.comp-name, a.subTitle").first.inner_text().strip()
                    except Exception:
                        pass
                    desc = ""
                    try:
                        desc = card.locator("span.job-desc, ul.job-description").first.inner_text().strip()
                    except Exception:
                        pass
                    if any(j["url"] == href for j in jobs):
                        continue
                    jobs.append({
                        "platform": "naukri",
                        "title": title_txt,
                        "company": company,
                        "location": location,
                        "url": href,
                        "description": desc[:6000],
                        "easy_apply": True,  # naukri has 1-click apply on many
                    })
                except Exception:
                    continue
            if len(jobs) >= max_results:
                break
            page.mouse.wheel(0, 1800)
            _human_pause(1.5, 3)
    except Exception as e:
        print(f"[naukri] search issue for '{title}': {e}")
    return jobs


# ----------------------------------------------------------------------------
# API-based remote job boards (no browser / no login needed)
# ----------------------------------------------------------------------------
# These use free, public JSON APIs. They are polite (one request per search)
# and wrapped in try/except so a failure just returns [] without breaking the
# rest of the run. Their jobs are remote, so `location` is informational only.

def _fix_text(s: str) -> str:
    """Repair double-encoded UTF-8 (mojibake like 'QuÃ­micos' -> 'Químicos')
    that some feeds return. Falls back to the original if repair fails."""
    if not s:
        return ""
    s = str(s).strip()
    try:
        return s.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return s


def _http_get_json(url: str, timeout: int = 25):
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (job-apply-bot; personal use)",
        "Accept": "application/json",
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def _within_hours(date_str: str, hours: int) -> bool:
    """Best-effort 'posted recently' check. If the date can't be parsed we
    keep the job (better to show it than silently drop it)."""
    if not date_str:
        return True
    txt = str(date_str).strip().replace("Z", "+00:00")
    for fmt in (None,):  # try ISO first
        try:
            dt = datetime.fromisoformat(txt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt >= datetime.now(timezone.utc) - timedelta(hours=hours)
        except Exception:
            break
    return True


def search_remotive(page, title: str, location: str,
                    posted_within_hours: int, max_results: int) -> list[dict]:
    """Remotive free public API: https://remotive.com/api/remote-jobs
    `page` is accepted for a uniform signature but not used."""
    jobs = []
    try:
        url = ("https://remotive.com/api/remote-jobs?search="
               + urllib.parse.quote(title) + f"&limit={max_results}")
        data = _http_get_json(url)
        for j in data.get("jobs", [])[:max_results]:
            if not _within_hours(j.get("publication_date"), posted_within_hours):
                continue
            jobs.append({
                "platform": "remotive",
                "title": j.get("title", "").strip(),
                "company": j.get("company_name", "").strip(),
                "location": j.get("candidate_required_location", "Remote") or "Remote",
                "url": j.get("url", ""),
                "description": (j.get("description", "") or "")[:6000],
                "easy_apply": False,  # applies on the company site — review only
            })
    except Exception as e:
        print(f"[remotive] search issue for '{title}': {e}")
    return jobs


# RemoteOK's plain /api returns only the ~100 newest jobs across ALL fields,
# so niche IT roles get crowded out. Tag-filtered queries return far more
# relevant results. These tags cover Linux / sysadmin / IT / infra roles.
REMOTEOK_TAGS = ["devops", "linux", "sysadmin", "cloud", "it",
                 "infrastructure", "sre"]


def search_remoteok(page, title: str, location: str,
                    posted_within_hours: int, max_results: int) -> list[dict]:
    """RemoteOK free public API: https://remoteok.com/api
    We pull a few relevant tag feeds plus the general feed, pool them, then
    keep jobs whose title/tags match the search title's words. The first list
    element of each feed is a legal/metadata blob — skip it."""
    jobs = []
    seen = set()
    # Generic words that shouldn't match on their own (an HR "Administrator"
    # is not a match for "System Administrator"). Require a *specific* word,
    # or two words together.
    generic = {"administrator", "engineer", "support", "specialist",
               "analyst", "manager", "technician", "assistant"}
    words = [w for w in title.lower().split() if len(w) > 2]
    specific = [w for w in words if w not in generic]
    # Only use category-relevant tag feeds. The general /api feed mixes in all
    # fields (hospitality, logistics, etc.) whose descriptions coincidentally
    # contain words like "system"/"support", so it produces false matches.
    feeds = [
        "https://remoteok.com/api?tags=" + urllib.parse.quote(t)
        for t in REMOTEOK_TAGS
    ]
    try:
        for feed in feeds:
            if len(jobs) >= max_results:
                break
            try:
                data = _http_get_json(feed)
            except Exception:
                continue
            rows = data[1:] if isinstance(data, list) and data else []
            for j in rows:
                if len(jobs) >= max_results:
                    break
                if not isinstance(j, dict):
                    continue
                url = j.get("url") or j.get("apply_url", "")
                if not url or url in seen:
                    continue
                pos = str(j.get("position", ""))
                # Match against the JOB TITLE ONLY. Some RemoteOK listings are
                # spammed with dozens of tags (every category), so matching on
                # tags lets janitor/hospitality jobs slip in. A genuine role
                # names the work in its title.
                haystack = pos.lower()
                # Match rule: a SPECIFIC title word (e.g. "linux", "system"),
                # OR at least two generic words together.
                specific_hit = any(w in haystack for w in specific)
                generic_hits = sum(1 for w in words if w in haystack)
                if not (specific_hit or generic_hits >= 2):
                    continue
                if not _within_hours(j.get("date"), posted_within_hours):
                    continue
                seen.add(url)
                jobs.append({
                    "platform": "remoteok",
                    "title": _fix_text(pos),
                    "company": _fix_text(j.get("company", "")),
                    "location": _fix_text(j.get("location") or "Remote"),
                    "url": url,
                    "description": _fix_text(j.get("description", ""))[:6000],
                    "easy_apply": False,  # applies on the company site — review only
                })
    except Exception as e:
        print(f"[remoteok] search issue for '{title}': {e}")
    return jobs
