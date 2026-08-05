#!/usr/bin/env python3
"""
main.py — Job Auto-Apply Bot
============================
Discovers TODAY's jobs on LinkedIn + Naukri that match your resume, ranks
them, and (optionally) applies.

Usage:
    python main.py                # use config.yaml
    python main.py --login        # open browsers to log in & save session
    python main.py --dry-run      # discover + rank only, never apply

First run: use `--login` once to sign in to LinkedIn & Naukri. The session
is saved locally so future runs are automatic.

Read config.yaml to control everything (search terms, apply mode, profile).
"""

from __future__ import annotations
import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path

import yaml
from rich.console import Console
from rich.table import Table

import resume_parser
import matcher
import scrapers
import applier
import preflight

console = Console()
HERE = Path(__file__).resolve().parent


def load_config() -> dict:
    with open(HERE / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def open_browser(cfg, login_mode=False):
    from playwright.sync_api import sync_playwright
    pw = sync_playwright().start()
    session_dir = HERE / cfg["browser"].get("user_data_dir", ".browser_session")
    # Which browser to drive. "msedge" / "chrome" use the copy already
    # installed on your PC (no `playwright install` needed). Blank / "chromium"
    # uses Playwright's bundled Chromium.
    channel = str(cfg["browser"].get("channel", "") or "").strip().lower()
    launch_kwargs = dict(
        user_data_dir=str(session_dir),
        headless=cfg["browser"].get("headless", False) and not login_mode,
        args=["--disable-blink-features=AutomationControlled"],
        viewport={"width": 1360, "height": 900},
    )
    if channel in ("msedge", "chrome", "chrome-beta", "msedge-beta", "msedge-dev"):
        launch_kwargs["channel"] = channel
    try:
        ctx = pw.chromium.launch_persistent_context(**launch_kwargs)
    except Exception as e:
        pw.stop()
        raise RuntimeError(
            f"Could not launch browser channel '{channel or 'chromium'}': {e}\n"
            "If you set channel: \"msedge\", make sure Microsoft Edge is "
            "installed. Otherwise set channel to \"\" in config.yaml and run "
            "`python -m playwright install chromium`."
        )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    return pw, ctx, page


def do_login(cfg):
    pw, ctx, page = open_browser(cfg, login_mode=True)
    console.print("[bold cyan]Log in to LinkedIn, then Naukri, in the window that opened.[/]")
    page.goto("https://www.linkedin.com/login")
    input("Press ENTER once you're logged in to LinkedIn... ")
    page.goto("https://www.naukri.com/nlogin/login")
    input("Press ENTER once you're logged in to Naukri... ")
    console.print("[green]Session saved. You won't need to log in next time.[/]")
    ctx.close(); pw.stop()


def discover(cfg, resume, page) -> list[dict]:
    s = cfg["search"]
    all_jobs = []

    # Support BOTH the old single "location" and the new "locations" list.
    # If "locations" exists, use it; otherwise fall back to "location".
    locations = s.get("locations")
    if not locations:
        single = s.get("location", "India")
        locations = [single]

    # Naukri is an India-only job board, so only search it for these.
    naukri_ok = ("india", "remote", "gulf")

    # Which sources are enabled (default all on if the section is missing).
    portals = s.get("portals", {})
    def on(name):
        return portals.get(name, True)

    hours = s["posted_within_hours"]
    cap = s["max_results_per_platform"]

    # Press Ctrl+C during search to STOP searching and jump straight to
    # applying with whatever has been found so far. We catch KeyboardInterrupt
    # here so the run continues into the apply phase instead of quitting.
    try:
        # --- Browser-based portals: searched per location ---
        for location in locations:
            for title in s["titles"]:
                if on("linkedin"):
                    console.print(f"[cyan]Searching LinkedIn for[/] '{title}' in '{location}'...")
                    try:
                        all_jobs += scrapers.search_linkedin(page, title, location, hours, cap)
                    except Exception as e:
                        console.print(f"[red]LinkedIn error:[/] {e}")

                # Only run Naukri where it actually has listings (India / Remote / Gulf).
                if on("naukri") and any(k in location.lower() for k in naukri_ok):
                    console.print(f"[cyan]Searching Naukri for[/] '{title}' in '{location}'...")
                    try:
                        all_jobs += scrapers.search_naukri(page, title, location, hours, cap)
                    except Exception as e:
                        console.print(f"[red]Naukri error:[/] {e}")

        # --- API-based remote portals: global, so searched ONCE per title (not
        #     per location) to avoid duplicate calls. No browser/login needed. ---
        for title in s["titles"]:
            if on("remotive"):
                console.print(f"[cyan]Searching Remotive (remote) for[/] '{title}'...")
                try:
                    all_jobs += scrapers.search_remotive(page, title, "Remote", hours, cap)
                except Exception as e:
                    console.print(f"[red]Remotive error:[/] {e}")
            if on("remoteok"):
                console.print(f"[cyan]Searching RemoteOK (remote) for[/] '{title}'...")
                try:
                    all_jobs += scrapers.search_remoteok(page, title, "Remote", hours, cap)
                except Exception as e:
                    console.print(f"[red]RemoteOK error:[/] {e}")
    except KeyboardInterrupt:
        console.print(f"\n[bold yellow]Search stopped by you (Ctrl+C).[/] "
                      f"Continuing with the {len(all_jobs)} jobs found so far...")

    # de-dup by url
    seen, unique = set(), []
    for j in all_jobs:
        if j["url"] not in seen:
            seen.add(j["url"]); unique.append(j)
    return unique


def show_table(matches):
    table = Table(title="Matched jobs (today)", show_lines=False)
    table.add_column("#", justify="right", style="dim")
    table.add_column("Score", justify="right")
    table.add_column("Platform")
    table.add_column("Title")
    table.add_column("Company")
    for i, j in enumerate(matches, 1):
        color = "green" if j["score"] >= 70 else "yellow" if j["score"] >= 55 else "white"
        table.add_row(str(i), f"[{color}]{j['score']}[/]", j["platform"],
                      j["title"][:45], (j.get("company") or "")[:28])
    console.print(table)


def save_report(matches):
    stamp = datetime.now().strftime("%Y-%m-%d")
    out = HERE / f"jobs_{stamp}.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["score", "platform", "title", "company", "location",
                    "easy_apply", "status", "url"])
        for j in matches:
            w.writerow([j["score"], j["platform"], j["title"], j.get("company", ""),
                        j.get("location", ""), j.get("easy_apply", ""),
                        j.get("status", ""), j["url"]])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--login", action="store_true", help="Log in and save session")
    ap.add_argument("--dry-run", action="store_true", help="Discover & rank only")
    ap.add_argument("--skip-preflight", action="store_true",
                    help="Skip the prerequisite check (not recommended)")
    args = ap.parse_args()

    cfg = load_config()

    if args.login:
        do_login(cfg)
        return

    # ---- Prerequisite check: verify everything important is present first ----
    if not args.skip_preflight:
        console.print("[bold]Running preflight prerequisite check...[/]")
        ok, _ = preflight.run_preflight(cfg, verbose=True)
        if not ok:
            console.print("[bold red]Preflight failed. Aborting — nothing was "
                          "searched or applied.[/] Fix the items above, then re-run.")
            sys.exit(1)
        console.print()

    # Parse resume
    resume_path = Path(cfg["resume"]["path"])
    if not resume_path.is_absolute():
        resume_path = HERE / resume_path
    if not resume_path.exists():
        console.print(f"[red]Resume not found at {resume_path}.[/] "
                      "Put your resume there or update config.yaml.")
        sys.exit(1)
    console.print(f"[cyan]Reading resume:[/] {resume_path.name}")
    resume = resume_parser.parse_resume(resume_path)
    console.print(f"  Detected titles: {', '.join(resume['titles']) or '—'}")
    console.print(f"  Detected skills: {', '.join(resume['skills'][:12])}...")

    pw, ctx, page = open_browser(cfg)
    try:
        jobs = discover(cfg, resume, page)
        console.print(f"[bold]Found {len(jobs)} jobs posted in last "
                      f"{cfg['search']['posted_within_hours']}h.[/]")

        # First pass: rank by title (descriptions not yet fetched — fast).
        ranked = matcher.rank_jobs(resume, jobs, cfg["matching"])

        # Fetch full descriptions ONLY for the top-N ranked jobs, then re-rank
        # those for a more accurate final score. This is the big speedup: we
        # skip opening pages for the long tail of weak matches.
        enrich_n = cfg["search"].get("enrich_top_n", 15)
        if enrich_n and ranked:
            console.print(f"[cyan]Fetching details for top {min(enrich_n, len(ranked))} "
                          f"matches to refine scores...[/]")
            try:
                scrapers.enrich_descriptions(page, ranked, enrich_n)
            except KeyboardInterrupt:
                console.print("[yellow]Stopped fetching details (Ctrl+C). "
                              "Using scores so far.[/]")
            ranked = matcher.rank_jobs(resume, ranked, cfg["matching"])

        matches = matcher.filter_matches(ranked, cfg["matching"])
        console.print(f"[bold green]{len(matches)} match your resume "
                      f"(score >= {cfg['matching']['min_score']}).[/]")
        show_table(matches)

        mode = cfg["apply"]["mode"]
        if args.dry_run:
            mode = "off"
        if mode == "off":
            console.print("[yellow]Apply mode is OFF — not applying.[/]")
        else:
            applied = 0
            cap = cfg["apply"]["max_applications_per_run"]
            console.print(f"\n[bold]Starting apply phase ({mode}).[/] For each "
                          f"job the page opens in the browser; in the terminal "
                          f"press [bold]ENTER[/] for the next job or [bold]q[/] to stop.")
            for j in matches:
                if applied >= cap:
                    console.print(f"[yellow]Hit daily cap of {cap}.[/]")
                    break
                if not cfg["apply"]["platforms"].get(j["platform"], False):
                    j["status"] = "skipped (platform off)"
                    continue
                console.print(f"\n[bold]Applying[/] ({mode}): "
                              f"{j['title']} @ {j.get('company','')}")
                if j["platform"] == "linkedin":
                    j["status"] = applier.apply_linkedin(page, j, cfg["profile"], mode)
                elif j["platform"] == "naukri":
                    j["status"] = applier.apply_naukri(page, j, cfg["profile"], mode)
                else:  # remotive, remoteok — external company sites
                    j["status"] = applier.apply_external(page, j, cfg["profile"], mode)
                # User asked to quit the apply phase.
                if j["status"] == "QUIT":
                    j["status"] = "not applied (you stopped)"
                    console.print("[bold yellow]Apply phase stopped by you.[/]")
                    break
                console.print(f"  -> {j['status']}")
                if j["status"].startswith(("applied", "review")):
                    applied += 1

        report = save_report(matches)
        console.print(f"\n[green]Report saved:[/] {report}")
    finally:
        ctx.close(); pw.stop()


if __name__ == "__main__":
    main()
