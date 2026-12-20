"""Paperboy LN AI Times: build and deliver each reader's morning newspaper.

  python -m paperboy.main run                          # hourly job: confirmations + due editions
  python -m paperboy.main preview --profile p.json     # build one edition to an HTML file
  python -m paperboy.main preview --profile p.json --offline   # same, no network or AI (test data)
"""
from __future__ import annotations

import argparse
import json
import os
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from . import render
from .editor import Editor, OfflineEditor
from .feeds import Story, fetch, parse_feed
from concurrent.futures import ThreadPoolExecutor

from . import classroom
from .sections import ADVICE_DISCLAIMERS, EXPLAINER_PAGES, SECTIONS, feeds_for, plan_pages, rules_for, section_emoji

MAX_PAGES = 6
MAIN_STORIES = 2
QUICK_BITES = 3
FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"


def site(path: str, token: str) -> str:
    return f"{os.environ.get('SITE_URL', 'https://example.com').rstrip('/')}/{path}?token={token}"


def build_page(key: str, profile: dict, editor: Editor, offline: bool = False) -> dict:
    title, emoji, desc = SECTIONS[key]
    if offline:
        fx = FIXTURES / f"{key}.xml"
        stories: list[Story] = parse_feed(fx.read_bytes()) if fx.exists() else []
    else:
        stories = fetch(feeds_for(key, profile))
    with_photos = sum(1 for s in stories if s.image)
    print(f"  {title}: {len(stories)} candidates ({with_photos} with photos)")
    args = (profile, title, desc, stories, MAIN_STORIES, QUICK_BITES, key in EXPLAINER_PAGES, rules_for(key, profile))
    edited = None
    for attempt in range(2):  # the AI is sometimes busy: wait and try the page once more
        try:
            edited = editor.edit_page(*args)
            break
        except Exception as exc:
            print(f"  ! editor failed for {title} (try {attempt + 1}): {exc}")
            if attempt == 0 and not getattr(editor, "dead", False):
                time.sleep(30)
    if edited is None:  # still deliver a clean page without AI
        edited = OfflineEditor().edit_page(*args)
    return {"key": key, "title": title, "emoji": section_emoji(key, profile),
            "disclaimer": ADVICE_DISCLAIMERS.get(key), **edited}


def build_pages(profile: dict, editor: Editor, offline: bool = False) -> list[dict]:
    keys = plan_pages(profile, MAX_PAGES)
    with ThreadPoolExecutor(max_workers=2) as pool:  # pages are built in parallel to stay fast
        return list(pool.map(lambda k: build_page(k, profile, editor, offline), keys))


def build_lesson(profile: dict, editor: Editor, today, offline: bool = False) -> dict | None:
    """The Daily Engineering Classroom at the end of every paper."""
    if offline or isinstance(editor, OfflineEditor):
        return None
    for attempt in range(2):
        try:
            lesson = classroom.build_lesson(editor, profile, today, os.environ.get("SITE_URL", "https://example.com"))
            if lesson:
                print(f"  Classroom day {lesson['day']}: {lesson['topic']}")
                return lesson
        except Exception as exc:
            print(f"  ! classroom failed (try {attempt + 1}): {exc}")
            if getattr(editor, "dead", False):
                break
            time.sleep(30)
    return None


def confirm_email(sub: dict) -> str:
    link = site("confirm.html", sub["token"])
    first = sub["name"].split()[0]
    return (f'<div style="font:16px/1.6 Georgia,serif;max-width:560px;margin:auto;padding:24px">'
            f'<h1 style="font:700 28px Georgia,serif">Paperboy LN AI Times</h1>'
            f'<p>Hi {first}, thanks for signing up! Please confirm your email to start getting your '
            f'personal newspaper every morning.</p>'
            f'<p><a href="{link}" style="background:#111;color:#fff;padding:12px 18px;text-decoration:none">'
            f'Confirm my subscription</a></p>'
            f'<p style="color:#777;font-size:13px">If you didn\'t sign up, just ignore this email.</p></div>')


def run(now_utc: datetime | None = None):
    from .services import Mailer, Subscribers
    db, mail, editor = Subscribers(), Mailer(), Editor()
    now_utc = now_utc or datetime.now(ZoneInfo("UTC"))
    failures = 0

    for sub in db.with_status("pending"):
        if not sub.get("confirm_sent_at"):
            try:
                mail.send(sub["email"], "Confirm your Paperboy LN AI Times subscription", confirm_email(sub))
            except Exception as exc:  # one bad address must not stop everyone else's paper
                print(f"! confirmation failed for subscriber {sub['id']}: {exc}")
                if "Resend 4" in str(exc):  # permanent (e.g. unverified recipient): don't retry every hour
                    db.mark(sub["id"], confirm_sent_at=now_utc.isoformat())
                else:
                    failures += 1
                continue
            db.mark(sub["id"], confirm_sent_at=now_utc.isoformat())
            print(f"confirmation sent to subscriber {sub['id']}")

    send_now = os.environ.get("SEND_NOW_EMAIL", "").strip().lower()
    candidates = db.with_status("active") + (db.with_status("pending") if send_now else [])
    for sub in candidates:
        local = now_utc.astimezone(ZoneInfo(sub.get("timezone") or "America/Phoenix"))
        forced = bool(send_now) and sub["email"].lower() == send_now
        if not forced and (local.hour != sub["delivery_hour"] or sub.get("last_sent_on") == local.date().isoformat()):
            continue
        print(f"edition for subscriber {sub['id']}")
        pages = build_pages(sub, editor)
        lesson = build_lesson(sub, editor, local.date())
        unsub = site("unsubscribe.html", sub["token"])
        if os.environ.get("SAVE_HTML_DIR"):  # keep a copy of the edition for test screenshots
            Path(os.environ["SAVE_HTML_DIR"]).mkdir(parents=True, exist_ok=True)
            Path(os.environ["SAVE_HTML_DIR"], "edition.html").write_text(render.render(sub, pages, local, unsub, lesson))
        try:
            mail.send(sub["email"], render.subject(sub, local), render.render(sub, pages, local, unsub, lesson), unsub)
        except Exception as exc:
            print(f"! edition failed for subscriber {sub['id']}: {exc}")
            failures += 1
            continue
        print(f"edition sent to subscriber {sub['id']}")
        if not forced:
            db.mark_sent(sub["id"], local.date())
    if failures:
        raise SystemExit(f"{failures} email(s) failed; see messages above")


def preview(profile_path: str, out: str, offline: bool):
    profile = json.loads(Path(profile_path).read_text())
    now = datetime.now(ZoneInfo(profile.get("timezone", "America/Phoenix")))
    editor = OfflineEditor() if offline or not os.environ.get("GEMINI_API_KEY") else Editor()
    pages = build_pages(profile, editor, offline)
    html = render.render(profile, pages, now, "#", build_lesson(profile, editor, now.date(), offline))
    Path(out).write_text(html)
    print(f"wrote {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(prog="paperboy")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run")
    p = sub.add_parser("preview")
    p.add_argument("--profile", required=True)
    p.add_argument("--out", default="edition.html")
    p.add_argument("--offline", action="store_true")
    a = ap.parse_args()
    run() if a.cmd == "run" else preview(a.profile, a.out, a.offline)
