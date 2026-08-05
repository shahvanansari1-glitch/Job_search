# Job Auto-Apply Bot

Finds jobs posted **today** on **LinkedIn** and **Naukri** that match your
**resume**, ranks them by fit, and can apply for you — in three safety modes.

> ⚠️ **Read this first.** LinkedIn and Naukri prohibit automated scraping and
> auto-applying in their Terms of Service. Automated submitting can trigger
> CAPTCHAs and, in the worst case, get your account restricted. This tool is
> for personal, low-volume use. It runs a **visible browser using your own
> login**, moves slowly, and defaults to a **review** mode where *you* click
> the final Submit. Push it to full automation only if you accept that risk.

---

## What it does

1. Reads your resume (PDF/DOCX) and extracts your titles, skills, keywords.
2. Searches LinkedIn + Naukri for jobs posted in the last 24 hours.
3. Scores each job against your resume (0–100) and ranks them.
4. Depending on `apply.mode`:
   - **off** – just shows you the ranked list (safest).
   - **review** – opens each job, fills what it can, pauses for you to submit.
   - **auto** – tries to submit automatically (risky).
5. Saves a `jobs_YYYY-MM-DD.csv` report of everything it found + status.

---

## Setup (one time)

You need **Python 3.10, 3.11, or 3.12**.

> ⚠️ **Do NOT use Python 3.13 or 3.14.** They're too new — some dependencies
> (like `greenlet`, used by Playwright) have no prebuilt wheels yet, so pip
> tries to compile them and fails with *"Microsoft Visual C++ 14.0 is
> required."* Python 3.12 installs cleanly with zero compiling.
>
> Check your version with `python --version`. If it says 3.13/3.14, install
> Python 3.12 from python.org and use it (see commands below).

```bash
cd "Job apply"

# 1. Install dependencies
pip install -r requirements.txt

# 2. Browser: the bot is set to use Microsoft Edge (already on your PC),
#    so NO browser download is needed. (config.yaml -> browser.channel: "msedge")
#    Prefer bundled Chromium instead? Set channel: "" and run:
#        python -m playwright install chromium

# 3. (Only if your resume is an image/scanned PDF) install OCR tools:
#    - Windows: install "Tesseract-OCR" and "Poppler", add both to PATH
#    Your current resume.pdf HAS no text layer, so OCR IS required.
#    The bot already OCRs it automatically once these tools are installed.

# 4. Your resume is already in the folder (resume.pdf) and config.yaml is
#    pre-filled with your details, titles, and Linux/IT search terms.

# 5. Log in once (saves your session so future runs are automatic)
python main.py --login
```

## Everyday use — you run it manually, when you want

There is **no automatic schedule** (by your choice). Trigger a run whenever
you like. Two easy ways:

**Double-click a launcher (Windows):**
- `check.bat` — runs only the prerequisite check (fast, safe, applies nothing)
- `run.bat` — runs the full job check in review mode

**Or from a terminal:**
```bash
# Just verify everything is set up correctly
python preflight.py

# Discover + rank only, don't apply
python main.py --dry-run

# Full run in review mode (you click Submit on each job)
python main.py
```

## Prerequisite check (preflight)

Every run **starts by checking that everything important is present** —
packages installed, resume readable (via OCR if needed), profile filled,
browser installed, login session saved. If any critical item is missing, the
bot **stops and tells you what to fix** instead of failing halfway. Run it on
its own anytime with `python preflight.py` or `check.bat`.

---

## Configuration (`config.yaml`)

| Key | What it controls |
|-----|------------------|
| `resume.path` | Path to your resume file |
| `search.titles` | Job titles to search for |
| `search.location` | Where to search |
| `search.posted_within_hours` | 24 = only today's posts |
| `matching.min_score` | Minimum fit score (0–100) to count as a match |
| `apply.mode` | `off` / `review` / `auto` |
| `apply.max_applications_per_run` | Daily safety cap |
| `profile.*` | Answers used to auto-fill application forms |
| `browser.headless` | `false` = watch the browser (recommended) |

---

## Running it automatically each morning

**Windows (Task Scheduler):** create a Basic Task, trigger *Daily* at e.g.
8:00 AM, action *Start a program*:
- Program: `python`
- Arguments: `main.py`
- Start in: the full path to this folder

Keep `apply.mode: review` or `off` for scheduled runs — you don't want an
unattended browser stuck on a CAPTCHA.

---

## Important limitations & honesty

- **Selectors break.** LinkedIn/Naukri change their HTML frequently. If the
  bot stops finding jobs, the CSS selectors in `scrapers.py` need updating.
- **CAPTCHAs stop automation.** The bot pauses and waits for you to solve
  them — it will never bypass them.
- **Auto mode is best-effort.** Multi-step forms with custom screening
  questions will fall back to asking you to finish manually.
- **Your account, your risk.** Heavy automated use violates ToS. Keep volumes
  low and prefer `review` mode.

The genuinely reliable value here is **discovery + ranking**: it saves you
the hours of manually searching and filtering. Treat the auto-apply as a
convenience layer on top, not a fire-and-forget robot.
