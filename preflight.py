"""
preflight.py
------------
Prerequisite checker. Verifies everything important is present BEFORE the bot
tries to search or apply. Run it standalone:

    python preflight.py

or it runs automatically at the start of main.py. If any *critical* check
fails, main.py refuses to proceed.

Checks:
  1. Python packages (playwright, pdfplumber, yaml, rich, rapidfuzz)
  2. config.yaml exists and is valid
  3. Resume file exists AND yields readable text (OCR fallback counts)
  4. OCR tools present IF the resume needs them
  5. Profile fields filled (not placeholder values)
  6. Playwright Chromium browser installed
  7. Saved login session exists (warn only — created by `--login`)
"""

from __future__ import annotations
import importlib.util
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent

# (label, is_critical, message)
Result = tuple[str, bool, bool, str]  # name, ok, critical, detail


def _check_packages() -> list[Result]:
    results = []
    required = {
        "playwright": True, "pdfplumber": True, "yaml": True,
        "rich": True, "rapidfuzz": True,
    }
    for mod, critical in required.items():
        ok = importlib.util.find_spec(mod) is not None
        detail = "" if ok else f"missing — run: pip install -r requirements.txt"
        results.append((f"package:{mod}", ok, critical, detail))
    return results


def _check_config() -> tuple[list[Result], dict | None]:
    cfg_path = HERE / "config.yaml"
    if not cfg_path.exists():
        return [("config.yaml", False, True, "not found")], None
    try:
        import yaml
        with open(cfg_path, encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
        return [("config.yaml", True, True, "loaded")], cfg
    except Exception as e:
        return [("config.yaml", False, True, f"invalid: {e}")], None


def _check_resume(cfg: dict) -> list[Result]:
    results = []
    path = Path(cfg["resume"]["path"])
    if not path.is_absolute():
        path = HERE / path
    if not path.exists():
        return [("resume:file", False, True,
                 f"not found at {path} — add it or fix resume.path in config")]
    results.append(("resume:file", True, True, str(path.name)))
    # Can we actually read text out of it?
    try:
        import resume_parser
        text = resume_parser.read_resume_text(path)
        if len(text.strip()) < 30:
            results.append(("resume:text", False, True,
                            "no readable text extracted (even after OCR)"))
        else:
            results.append(("resume:text", True, False,
                            f"{len(text.strip())} chars extracted"))
    except RuntimeError as e:
        # OCR needed but unavailable
        results.append(("resume:text", False, True, str(e).splitlines()[0]))
    except Exception as e:
        results.append(("resume:text", False, True, f"read error: {e}"))
    return results


def _check_ocr_tools(cfg: dict) -> list[Result]:
    """Only critical if the resume is a PDF that likely needs OCR. We report
    it as informational otherwise."""
    path = Path(cfg["resume"]["path"])
    if not path.is_absolute():
        path = HERE / path
    if path.suffix.lower() != ".pdf":
        return []
    tesseract = shutil.which("tesseract") is not None
    poppler = shutil.which("pdftoppm") is not None
    has_pkgs = (importlib.util.find_spec("pdf2image") is not None
                and importlib.util.find_spec("pytesseract") is not None)
    ok = tesseract and poppler and has_pkgs
    missing = []
    if not tesseract:
        missing.append("tesseract")
    if not poppler:
        missing.append("poppler/pdftoppm")
    if not has_pkgs:
        missing.append("pip: pdf2image/pytesseract")
    detail = "available" if ok else f"missing: {', '.join(missing)} (only needed if PDF lacks text)"
    # Not critical on its own — resume:text check decides if OCR was actually required.
    return [("ocr:tools", ok, False, detail)]


PLACEHOLDERS = {
    "Your Name", "you@example.com", "+91XXXXXXXXXX", "City, India", "",
}


def _check_profile(cfg: dict) -> list[Result]:
    results = []
    prof = cfg.get("profile", {})
    for field in ("full_name", "email", "phone"):
        val = str(prof.get(field, "")).strip()
        ok = val not in PLACEHOLDERS
        results.append((f"profile:{field}", ok, False,
                        val if ok else "still a placeholder — fill it in config.yaml"))
    return results


def _check_browser(cfg: dict) -> list[Result]:
    """Verify the configured browser is launchable. Supports Edge/Chrome
    channels (already on the PC) or Playwright's bundled Chromium."""
    channel = str(cfg.get("browser", {}).get("channel", "") or "").strip().lower()
    label = f"browser:{channel or 'chromium'}"
    edge_channels = {"msedge", "msedge-beta", "msedge-dev"}
    chrome_channels = {"chrome", "chrome-beta"}
    try:
        from playwright.sync_api import sync_playwright
        if channel in edge_channels or channel in chrome_channels:
            # Channel browsers use the system install. Actually try to launch
            # it headless — the only reliable way to know it's really there.
            try:
                with sync_playwright() as pw:
                    b = pw.chromium.launch(channel=channel, headless=True)
                    b.close()
                return [(label, True, True, f"{channel} launches OK")]
            except Exception as e:
                name = "Microsoft Edge" if channel in edge_channels else "Google Chrome"
                return [(label, False, True,
                         f"{name} not launchable ({str(e).splitlines()[0][:80]}). "
                         f"Install {name}, or set browser.channel: \"\" and run "
                         f"`python -m playwright install chromium`.")]
        # Bundled Chromium path
        with sync_playwright() as pw:
            exe = pw.chromium.executable_path
            ok = bool(exe) and Path(exe).exists()
        detail = "installed" if ok else "not installed — run: python -m playwright install chromium"
        return [(label, ok, True, detail)]
    except Exception as e:
        return [(label, False, True,
                 f"playwright issue: {e} — run: pip install -r requirements.txt")]


def _check_session(cfg: dict) -> list[Result]:
    session_dir = HERE / cfg["browser"].get("user_data_dir", ".browser_session")
    ok = session_dir.exists() and any(session_dir.iterdir()) if session_dir.exists() else False
    detail = "saved" if ok else "no saved login — run: python main.py --login (you'll do this once)"
    # Warn-only: the run can still start, it'll just need login.
    return [("login:session", ok, False, detail)]


def run_preflight(cfg: dict | None = None, verbose: bool = True) -> tuple[bool, list[Result]]:
    """Returns (all_critical_passed, results)."""
    results: list[Result] = []
    results += _check_packages()
    cfg_results, loaded = _check_config()
    results += cfg_results
    cfg = cfg or loaded
    if cfg:
        results += _check_resume(cfg)
        results += _check_ocr_tools(cfg)
        results += _check_profile(cfg)
        results += _check_browser(cfg)
        results += _check_session(cfg)

    critical_ok = all(ok for _, ok, critical, _ in results if critical)

    if verbose:
        _print_results(results, critical_ok)
    return critical_ok, results


def _print_results(results: list[Result], critical_ok: bool):
    try:
        from rich.console import Console
        from rich.table import Table
        console = Console()
        table = Table(title="Preflight — prerequisite check")
        table.add_column("Check")
        table.add_column("Status", justify="center")
        table.add_column("Detail", overflow="fold")
        for name, ok, critical, detail in results:
            if ok:
                status = "[green]PASS[/]"
            elif critical:
                status = "[red]FAIL[/]"
            else:
                status = "[yellow]WARN[/]"
            table.add_row(name, status, detail)
        console.print(table)
        if critical_ok:
            console.print("[bold green]All critical checks passed — good to go.[/]")
        else:
            console.print("[bold red]Critical checks failed — fix the FAIL rows above before running.[/]")
    except Exception:
        # Plain fallback
        for name, ok, critical, detail in results:
            tag = "PASS" if ok else ("FAIL" if critical else "WARN")
            print(f"[{tag}] {name}: {detail}")
        print("OK" if critical_ok else "FAILED — fix critical items.")


if __name__ == "__main__":
    ok, _ = run_preflight()
    raise SystemExit(0 if ok else 1)
