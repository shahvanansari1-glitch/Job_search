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
import urllib.parse
from datetime import datetime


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

    # Fetch descriptions for scoring (best-effort, slow & polite).
    for job in jobs[:max_results]:
        try:
            page.goto(job["url"], wait_until="domcontentloaded")
            _human_pause(1.5, 3)
            desc = page.locator(
                "div.jobs-description__content, #job-details, "
                "div.show-more-less-html__markup"
            ).first
            job["description"] = desc.inner_text().strip()[:6000]
        except Exception:
            pass
    return jobs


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
