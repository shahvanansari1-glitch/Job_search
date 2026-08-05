# Job Auto-Apply Bot — Project Documentation

A local tool that finds jobs posted **today** on **LinkedIn** and **Naukri**
that match your **resume**, ranks them by how well they fit, saves the results
to a spreadsheet, and (in review mode) opens each match so you can apply with
one click.

Everything runs on your own computer using your own browser login. Nothing is
uploaded anywhere.

---

## How the whole thing flows

```
  resume.docx
      │
      ▼
 [ resume_parser.py ]  reads your resume → titles, skills, keywords
      │
      ▼
 [ preflight.py ]      checks everything is installed & ready (runs first)
      │
      ▼
 [ scrapers.py ]       searches LinkedIn + Naukri for today's jobs
      │
      ▼
 [ matcher.py ]        scores each job 0–100 against your resume, ranks them
      │
      ▼
 [ main.py ]           prints the ranked table + saves jobs_YYYY-MM-DD.csv
      │
      ▼
 [ applier.py ]        (review mode) opens each match, pauses for you to submit
```

`main.py` is the conductor — it calls all the other pieces in order.

---

## What each file does

### Files you RUN

| File | What it is | When you use it |
|------|-----------|-----------------|
| **main.py** | The main program. Runs the full flow: preflight → search → rank → save → (optionally) apply. | The main command: `python main.py` |
| **preflight.py** | Prerequisite checker. Verifies packages, resume readability, browser, and profile before anything runs. Also runs automatically at the start of `main.py`. | `python preflight.py` to check setup |
| **run.bat** | Windows double-click launcher for a full run (calls `python main.py`). | Double-click instead of typing commands |
| **check.bat** | Windows double-click launcher for the preflight check only. | Double-click to verify setup |

### Files you EDIT

| File | What it is | What you change in it |
|------|-----------|----------------------|
| **config.yaml** | The control panel. All settings live here. | Search titles, location, apply mode, your name/email/phone, browser choice |
| **resume.docx** | Your resume, in text form so the bot can read it. | Replace with your own updated resume when it changes |

### The engine (you normally don't touch these)

| File | What it does |
|------|-------------|
| **resume_parser.py** | Opens your resume (PDF/DOCX/TXT), pulls out your job titles, skills, years of experience, and keywords. Has an OCR fallback for image-based PDFs. |
| **scrapers.py** | Finds jobs from four sources: **LinkedIn** and **Naukri** (via the browser), and **Remotive** and **RemoteOK** (via their free public JSON APIs — remote jobs, no login/browser needed). |
| **matcher.py** | Scores every job against your resume (title match + keyword overlap) on a 0–100 scale and sorts them best-first. |
| **applier.py** | Handles the application step. In "review" mode it fills what it can and waits for you to click Submit; in "auto" mode it tries to submit itself. Pauses for CAPTCHAs. |

### Support files

| File | What it is |
|------|-----------|
| **requirements.txt** | The list of Python packages the project needs. Used by `pip install -r requirements.txt`. |
| **README.md** | Quick-start setup and usage guide. |
| **DOCUMENTATION.md** | This file — the full explanation of every part. |
| **PREREQUISITES.md** | Setup guide to share with a friend (what to install, what to change). |
| **jobs_YYYY-MM-DD.csv** | Output file created after each run — the ranked list of jobs with scores, links, and apply status. Open it in Excel. |
| **.browser_session/** | Auto-created folder that stores your saved LinkedIn/Naukri login so you don't sign in every time. |
| **.gitignore** | Housekeeping — tells Git to ignore your resume, session, and result files if you ever version the project. |

---

## The output file (jobs_YYYY-MM-DD.csv)

After every run, a spreadsheet is saved with one row per job. Columns:

| Column | Meaning |
|--------|---------|
| `score` | Fit score 0–100 (higher = better match to your resume) |
| `platform` | linkedin or naukri |
| `title` | Job title |
| `company` | Employer |
| `location` | Job location |
| `easy_apply` | Whether it supports one-click apply |
| `status` | What happened: applied / review / skipped / etc. |
| `url` | Direct link to the job |

You can open this in Excel and sort by score, even after closing the terminal.

---

## The three apply modes (set in config.yaml → apply.mode)

| Mode | What it does | Risk |
|------|-------------|------|
**Job sources** (toggle each on/off in `config.yaml` → `search.portals`):
LinkedIn and Naukri use your browser login; **Remotive** and **RemoteOK** are
free remote-job APIs that need no login and always run. Remotive/RemoteOK
jobs redirect to the company's own site, so they're always review-only (the
bot opens them, you apply).

| `off` | Only finds and ranks jobs, saves the CSV. Never opens an application. | None — safest |
| `review` | Opens each matched job, fills what it can, then **pauses for you to review and click Submit**. | Low — you control every submit |
| `auto` | Tries to submit applications automatically with no review. | Higher — can trigger CAPTCHAs / account limits |

**Currently set to: `review`.**

---

## Typical daily use

1. `python preflight.py` — confirm everything is ready (or double-click `check.bat`)
2. `python main.py --dry-run` — find and rank today's jobs, save the CSV, apply to nothing
3. Open `jobs_YYYY-MM-DD.csv`, review the matches
4. `python main.py` — run in review mode to apply to the good ones (or double-click `run.bat`)

### Stopping early / applying to what's found

**During SEARCH:** press **Ctrl + C** to stop searching immediately and jump
straight to the apply phase with the jobs found so far.

**During APPLY (review mode):** the bot opens each job's page in the browser
and pauses. In the terminal:
  - press **ENTER** to move to the next job,
  - type **q** then ENTER to stop applying.
(A stray Ctrl+C at this prompt is treated as "next job" — it won't crash the
run.) The CSV report is always saved at the end either way.

IMPORTANT: the apply pages only open AFTER search finishes and the ranked
table is shown. If you pressed Ctrl+C expecting pages to open, that was the
old confusing behavior — now ENTER advances through applications, not Ctrl+C.

### Why it's fast now

LinkedIn/Naukri no longer open every job's page during search (that was the
slow part). The bot ranks jobs by title first, then fetches full descriptions
only for the top `enrich_top_n` matches (set in `config.yaml`) to refine their
scores. Fewer page loads = much faster runs.

---

## Important honesty notes

- LinkedIn and Naukri prohibit automated scraping/applying in their Terms of
  Service. This tool is built for personal, low-volume use, runs a visible
  browser with your own login, and defaults to review mode where *you* click
  Submit. Push it toward automation at your own risk.
- The website layouts change often. If the bot suddenly finds no jobs, the CSS
  selectors in `scrapers.py` may need updating.
- CAPTCHAs stop automation on purpose — the bot pauses and waits for you to
  solve them; it never bypasses them.
- The genuinely reliable value is **discovery + ranking** (it saves you hours
  of manual searching). Treat auto-apply as a convenience on top, not a
  fire-and-forget robot.
