"""Turn an edition into a newspaper-style HTML email."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
_env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html"]))


def paper_name(profile: dict) -> tuple[str, str]:
    first = (profile.get("name") or "Reader").split()[0].title()
    role = (profile.get("role") or "").strip()
    return f"The {first} Times", (f"{role} Edition" if role else "Morning Edition")


def render(profile: dict, pages: list[dict], when: datetime, unsubscribe_url: str = "#",
           lesson: dict | None = None) -> str:
    title, edition = paper_name(profile)
    return _env.get_template("edition.html").render(
        title=title,
        edition=edition,
        date=when.strftime("%A, %B %-d, %Y"),
        pages=[p for p in pages if p.get("lead")],
        teaser=" · ".join(p["lead"]["headline"] for p in pages if p.get("lead"))[:180],
        unsubscribe_url=unsubscribe_url,
        lesson=lesson,
    )


def subject(profile: dict, when: datetime) -> str:
    title, edition = paper_name(profile)
    return f"{title} · {edition} · {when.strftime('%b %-d')}"
