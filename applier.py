"""
applier.py
----------
Handles the application step for LinkedIn (Easy Apply) and Naukri.

Modes (set in config.yaml -> apply.mode):
  "off"    -> never called
  "review" -> fills what it can, then PAUSES for you to submit manually
  "auto"   -> attempts to click through and submit automatically

CAPTCHAs / verification: the bot cannot and should not solve these. When it
detects one, it pauses and waits for you to solve it in the visible browser.
"""

from __future__ import annotations
import time
import random


def _human_pause(a=1.0, b=2.5):
    time.sleep(random.uniform(a, b))


def _looks_like_captcha(page) -> bool:
    markers = ["captcha", "verify you are human", "security check",
               "unusual activity", "are you a robot"]
    try:
        body = page.locator("body").inner_text(timeout=2000).lower()
        return any(m in body for m in markers)
    except Exception:
        return False


def _wait_for_human(page, reason: str) -> str:
    """Pause so you can act in the browser. Returns a command:
       ''  -> Enter pressed (continue / done with this job)
       'q' -> you typed q (quit the apply phase)
    A stray Ctrl+C here is swallowed and treated as 'skip this job', so it
    never crashes the run or cancels the whole apply phase.
    """
    print(f"\n  [PAUSE] {reason}")
    print("  In the browser: complete the application. Then here press "
          "ENTER = next job,  q = stop applying.")
    while True:
        try:
            ans = input("  > ").strip().lower()
            return "q" if ans == "q" else ""
        except EOFError:
            time.sleep(20)
            return ""
        except KeyboardInterrupt:
            # Don't let Ctrl+C kill the run at the prompt — treat as "next".
            print("  (skipping to next job)")
            return ""


# ----------------------------------------------------------------------------
# LinkedIn Easy Apply
# ----------------------------------------------------------------------------
def apply_linkedin(page, job: dict, profile: dict, mode: str) -> str:
    """Returns a status string: applied / review / skipped / failed / captcha."""
    if not job.get("easy_apply"):
        return "skipped (not Easy Apply)"
    try:
        page.goto(job["url"], wait_until="domcontentloaded")
        _human_pause(2, 3.5)
        if _looks_like_captcha(page):
            _wait_for_human(page, "LinkedIn security check detected.")

        btn = page.locator("button.jobs-apply-button, button:has-text('Easy Apply')").first
        if btn.count() == 0:
            return "skipped (no Easy Apply button)"
        btn.click()
        _human_pause(1.5, 3)

        # Try to fill common fields.
        _fill_common_fields(page, profile)

        if mode == "review":
            cmd = _wait_for_human(page, f"Review & submit: {job['title']} @ {job['company']}")
            if cmd == "q":
                return "QUIT"
            return "review (you handled submit)"

        # AUTO mode: click Next/Review/Submit repeatedly.
        for _ in range(8):
            _human_pause(1, 2)
            if _looks_like_captcha(page):
                _wait_for_human(page, "LinkedIn security check during apply.")
            submit = page.locator("button:has-text('Submit application')")
            if submit.count() > 0:
                submit.first.click()
                _human_pause(1.5, 3)
                return "applied"
            nxt = page.locator("button:has-text('Next'), button:has-text('Review')")
            if nxt.count() > 0:
                nxt.first.click()
                _fill_common_fields(page, profile)
                continue
            break
        return "failed (multi-step form needs manual input)"
    except Exception as e:
        return f"failed ({e})"


def _fill_common_fields(page, profile: dict):
    """Best-effort fill of phone / experience / yes-no questions."""
    try:
        # Phone
        phone = page.locator("input[id*='phone'], input[name*='phone']")
        if phone.count() > 0 and profile.get("phone"):
            phone.first.fill(str(profile["phone"]))
    except Exception:
        pass
    # Numeric experience questions -> years_experience
    try:
        num_inputs = page.locator("input[type='text'][id*='numeric'], input[type='number']")
        for i in range(min(num_inputs.count(), 6)):
            el = num_inputs.nth(i)
            if (el.input_value() or "").strip() == "":
                el.fill(str(profile.get("years_experience", 0)))
    except Exception:
        pass
    # Radio yes/no -> default
    try:
        default = str(profile.get("default_yes_no", "Yes"))
        labels = page.locator(f"label:has-text('{default}')")
        for i in range(min(labels.count(), 8)):
            try:
                labels.nth(i).click(timeout=800)
            except Exception:
                pass
    except Exception:
        pass


# ----------------------------------------------------------------------------
# Naukri
# ----------------------------------------------------------------------------
def apply_naukri(page, job: dict, profile: dict, mode: str) -> str:
    try:
        page.goto(job["url"], wait_until="domcontentloaded")
        _human_pause(2, 3.5)
        if _looks_like_captcha(page):
            _wait_for_human(page, "Naukri security check detected.")

        apply_btn = page.locator(
            "button:has-text('Apply'), #apply-button, button.apply-button"
        ).first
        if apply_btn.count() == 0:
            return "skipped (no apply button)"

        if mode == "review":
            cmd = _wait_for_human(page, f"Review & apply: {job['title']} @ {job['company']}")
            if cmd == "q":
                return "QUIT"
            return "review (you handled submit)"

        apply_btn.click()
        _human_pause(2, 3)
        # Some Naukri jobs open a chatbot Q&A. If so, hand to human.
        if page.locator("div.chatbot_DrawerContentWrapper, .chatbot_Drawer").count() > 0:
            _wait_for_human(page, "Naukri asked screening questions.")
            return "review (screening questions)"
        # Confirmation toast
        if page.locator("text=successfully applied, text=Application sent").count() > 0:
            return "applied"
        return "applied (assumed)"
    except Exception as e:
        return f"failed ({e})"


# ----------------------------------------------------------------------------
# External / API-sourced remote jobs (Remotive, RemoteOK)
# ----------------------------------------------------------------------------
def apply_external(page, job: dict, profile: dict, mode: str) -> str:
    """Remotive/RemoteOK listings always redirect to the company's own site,
    which can't be auto-filled generically. So these are review-only: we open
    the posting and let you apply. In 'auto' mode we can't submit, so we still
    just open it and note that it needs manual completion."""
    try:
        page.goto(job["url"], wait_until="domcontentloaded")
        _human_pause(1.5, 3)
        if _looks_like_captcha(page):
            _wait_for_human(page, "Security check on the job site.")
        if mode == "review":
            cmd = _wait_for_human(page,
                                  f"Review & apply on company site: "
                                  f"{job['title']} @ {job.get('company','')}")
            if cmd == "q":
                return "QUIT"
            return "review (you applied on site)"
        # auto mode can't fill unknown external forms
        return "skipped (external site — apply manually via URL)"
    except Exception as e:
        return f"failed ({e})"
