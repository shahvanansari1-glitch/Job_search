# Setup Guide — Job Auto-Apply Bot

Share this with a friend so they can get the bot running on their own computer.
Follow the three sections in order.

---

## 1. Prerequisites — what you need before starting

- A **Windows PC** (these instructions are for Windows; it also works on
  Mac/Linux with minor changes).
- **Python 3.10, 3.11, or 3.12** installed.
  - ⚠️ **Do NOT use Python 3.13 or 3.14** — they are too new and some parts
    fail to install (they try to compile and error with *"Microsoft Visual
    C++ 14.0 is required"*). Python **3.12** is the safe choice.
  - Check your version: open PowerShell and run `python --version`.
  - Get Python 3.12 from: https://www.python.org/downloads/
    During install, **tick "Add Python to PATH."**
- **Microsoft Edge** browser (already on every Windows PC — nothing to install).
- Your own **LinkedIn** and **Naukri** accounts (you log in once).
- Your **resume** as a Word `.docx` file, or a text-based PDF (a PDF you can
  select/copy text from — not a scanned image).

---

## 2. Software / dependencies to install

Open **PowerShell**, go to the project folder, and run these commands one by one.

```powershell
# Go into the project folder (adjust the path to where you saved it)
cd "C:\Users\<yourname>\Job apply"

# Install all required Python packages
pip install -r requirements.txt
```

That single command installs everything the bot needs:

| Package | What it's for |
|---------|--------------|
| playwright | Controls the web browser (Edge) |
| pdfplumber | Reads text from PDF resumes |
| python-docx | Reads text from Word (.docx) resumes |
| pyyaml | Reads the settings file (config.yaml) |
| rich | Prints the nice colored tables |
| rapidfuzz | Scores how well jobs match the resume |
| pdf2image, pytesseract | OCR — only needed for image/scanned PDF resumes |

**Browser:** the bot is set to use **Microsoft Edge**, which is already
installed — so there is **no browser download step**. (If you prefer bundled
Chromium instead, set `browser.channel: ""` in `config.yaml` and run
`python -m playwright install chromium`.)

**OCR tools (only if your resume is a scanned/image PDF):** the easiest fix is
to use a Word `.docx` or a text-based PDF instead — then you can skip this
entirely. If you must use an image PDF, install:
- Tesseract: https://github.com/UB-Mannheim/tesseract/wiki (tick "Add to PATH")
- Poppler: https://github.com/oschwartz10612/poppler-windows/releases
  (unzip, then add its `...\Library\bin` folder to PATH)

---

## 3. Files to change (with locations)

All of these are in the project folder. You only need to edit **two** things.

### A) `config.yaml` — the settings file  *(REQUIRED)*

Open `config.yaml` in Notepad and change these:

| Setting | Location in file | Change it to |
|---------|-----------------|--------------|
| `resume.path` | near the top, under `resume:` | the filename of your resume, e.g. `"resume.docx"` |
| `search.titles` | under `search:` | the job titles YOU want (e.g. your role) |
| `search.location` | under `search:` | your city or "India" or "Remote" |
| `profile.full_name` | under `profile:` | your name |
| `profile.email` | under `profile:` | your email |
| `profile.phone` | under `profile:` | your phone |
| `profile.current_location` | under `profile:` | your city |
| `profile.years_experience` | under `profile:` | your years of experience |
| `apply.mode` | under `apply:` | keep as `"review"` (safe) unless you know what you're doing |

### B) Your resume file  *(REQUIRED)*

Put your resume in the project folder and make sure `config.yaml`'s
`resume.path` matches its filename.
- Best format: **Word `.docx`** or a **text-based PDF**.
- Avoid scanned/photo PDFs (they need the extra OCR tools above).

### C) Nothing else needs editing

The `.py` files (the engine) do **not** need changing for normal use.

---

## Once set up — how to run it

```powershell
# 1. Check everything is installed correctly (safe, applies to nothing)
python preflight.py

# 2. Log in once — opens Edge; sign into LinkedIn then Naukri
python main.py --login

# 3. Find & rank today's jobs, save a spreadsheet, apply to nothing
python main.py --dry-run

# 4. Full run in review mode — opens each match for you to click Submit
python main.py
```

Tip: you can also just **double-click `check.bat`** (to test setup) or
**`run.bat`** (to do a full run) instead of typing commands.

**To stop a run:** click the terminal window and press **Ctrl + C**.

Results are always saved to `jobs_YYYY-MM-DD.csv` in the project folder — open
it in Excel to see the ranked jobs with scores and links.
