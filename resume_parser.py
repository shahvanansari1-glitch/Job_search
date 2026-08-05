"""
resume_parser.py
----------------
Extracts searchable signal from a resume file (PDF or DOCX):
  - raw text
  - candidate skills / keywords
  - likely job titles
  - approximate years of experience

No external AI calls — everything runs locally.
"""

from __future__ import annotations
import re
from pathlib import Path
from collections import Counter

# A pragmatic tech/skill vocabulary. Extend freely for your field.
SKILL_VOCAB = {
    # languages
    "python", "java", "javascript", "typescript", "c++", "c#", "go", "golang",
    "rust", "ruby", "php", "scala", "kotlin", "swift", "sql", "bash", "r",
    # web / frameworks
    "react", "angular", "vue", "node", "nodejs", "express", "django", "flask",
    "fastapi", "spring", "spring boot", "rails", ".net", "next.js", "nestjs",
    # data / ml
    "pandas", "numpy", "pytorch", "tensorflow", "scikit-learn", "spark",
    "hadoop", "airflow", "kafka", "tableau", "power bi", "machine learning",
    "deep learning", "nlp", "data science", "etl", "snowflake", "databricks",
    # cloud / devops
    "aws", "azure", "gcp", "docker", "kubernetes", "terraform", "jenkins",
    "ci/cd", "linux", "git", "ansible", "helm", "prometheus", "grafana",
    # databases
    "mysql", "postgresql", "postgres", "mongodb", "redis", "elasticsearch",
    "cassandra", "dynamodb", "oracle", "sqlite",
    # general
    "rest", "graphql", "microservices", "agile", "scrum", "api", "html", "css",
    "selenium", "playwright", "pytest", "junit", "system design",
    # sysadmin / IT infrastructure / networking
    "rhel", "red hat", "centos", "ubuntu", "windows server", "systemd",
    "cron", "lvm", "raid", "nfs", "samba", "yum", "apt", "rpm",
    "ldap", "active directory", "group policy", "dns", "dhcp", "vpn", "ssh",
    "tcp/ip", "lan", "wan", "firewall", "apache", "nginx", "backup",
    "nagios", "zabbix", "vmware", "virtualization", "putty", "winscp", "rdp",
    "teamviewer", "anydesk", "servicenow", "jira", "freshdesk", "maximo",
    "sonicwall", "fortinet", "shell scripting", "patch management",
    "incident management", "sla", "itsm", "monitoring", "troubleshooting",
    "system administration", "infrastructure", "networking",
}

TITLE_HINTS = [
    "engineer", "developer", "analyst", "scientist", "manager", "architect",
    "consultant", "administrator", "designer", "lead", "specialist",
    "programmer", "devops", "sre", "qa", "tester",
]


def _read_pdf(path: Path) -> str:
    import pdfplumber
    text = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            text.append(page.extract_text() or "")
    joined = "\n".join(text).strip()
    # Some resumes (designer templates / scanned files) have no real text
    # layer — the text is outlined into vector shapes or is an image. If we
    # got essentially nothing, fall back to OCR.
    if len(joined) < 30:
        ocr = _ocr_pdf(path)
        if len(ocr.strip()) > len(joined):
            return ocr
    return joined


def _ocr_pdf(path: Path) -> str:
    """Rasterize each page and OCR it. Requires pdf2image + pytesseract and
    the system 'tesseract' + 'pdftoppm' (poppler) binaries."""
    try:
        from pdf2image import convert_from_path
        import pytesseract
    except ImportError:
        raise RuntimeError(
            "This resume PDF has no readable text and needs OCR. Install the "
            "OCR extras:\n"
            "    pip install pdf2image pytesseract\n"
            "and the system tools 'tesseract' and 'poppler' (pdftoppm).\n"
            "On Windows: install Tesseract-OCR and Poppler, add them to PATH.\n"
            "Alternatively, save your resume as a DOCX or a text-based PDF."
        )
    images = convert_from_path(str(path), dpi=200)
    return "\n".join(pytesseract.image_to_string(im) for im in images)


def _read_docx(path: Path) -> str:
    import docx
    doc = docx.Document(path)
    return "\n".join(p.text for p in doc.paragraphs)


def read_resume_text(path: str | Path) -> str:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Resume not found: {path}")
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _read_pdf(path)
    if suffix in (".docx", ".doc"):
        return _read_docx(path)
    if suffix in (".txt", ".md"):
        return path.read_text(encoding="utf-8", errors="ignore")
    raise ValueError(f"Unsupported resume format: {suffix} (use PDF/DOCX/TXT)")


def extract_skills(text: str) -> list[str]:
    lower = text.lower()
    found = []
    for skill in SKILL_VOCAB:
        # word-boundary-ish match (handles c++ / .net / ci/cd too)
        pattern = r"(?<![a-z0-9])" + re.escape(skill) + r"(?![a-z0-9])"
        if re.search(pattern, lower):
            found.append(skill)
    return sorted(set(found))


def extract_titles(text: str) -> list[str]:
    titles = []
    for line in text.splitlines():
        line_l = line.strip().lower()
        if not line_l or len(line_l) > 60:
            continue
        if any(h in line_l for h in TITLE_HINTS):
            cleaned = re.sub(r"[^a-zA-Z /+.#-]", " ", line).strip()
            cleaned = re.sub(r"\s+", " ", cleaned)
            if 2 <= len(cleaned.split()) <= 5:
                titles.append(cleaned.title())
    # de-dup, keep most common first
    counts = Counter(titles)
    return [t for t, _ in counts.most_common(5)]


def estimate_experience_years(text: str) -> int | None:
    # Look for explicit "X years" statements.
    matches = re.findall(r"(\d{1,2})\+?\s*years?", text.lower())
    if matches:
        return max(int(m) for m in matches)
    # Fall back to year ranges (2019 - 2024).
    years = [int(y) for y in re.findall(r"\b(19|20)\d{2}\b", text)]
    years = [int(y) for y in re.findall(r"\b(20\d{2}|19\d{2})\b", text)]
    if len(years) >= 2:
        return max(years) - min(years)
    return None


def keywords_for_matching(text: str) -> list[str]:
    """Top content words used to score job relevance."""
    words = re.findall(r"[a-zA-Z][a-zA-Z+.#-]{2,}", text.lower())
    stop = {
        "the", "and", "for", "with", "you", "are", "our", "from", "that",
        "this", "will", "have", "has", "was", "were", "your", "all", "can",
        "not", "but", "they", "their", "who", "how", "what", "when", "which",
        "work", "team", "using", "used", "including", "experience", "years",
    }
    words = [w for w in words if w not in stop and len(w) > 2]
    common = [w for w, _ in Counter(words).most_common(60)]
    # Skills always count as keywords
    return sorted(set(common) | set(extract_skills(text)))


def parse_resume(path: str | Path) -> dict:
    text = read_resume_text(path)
    return {
        "text": text,
        "skills": extract_skills(text),
        "titles": extract_titles(text),
        "experience_years": estimate_experience_years(text),
        "keywords": keywords_for_matching(text),
    }


if __name__ == "__main__":
    import sys, json
    p = sys.argv[1] if len(sys.argv) > 1 else "resume.pdf"
    data = parse_resume(p)
    data.pop("text")
    print(json.dumps(data, indent=2))
