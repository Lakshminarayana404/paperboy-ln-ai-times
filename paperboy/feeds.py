"""Fetch candidate stories from RSS feeds."""
from __future__ import annotations

import html
import re
import time
from dataclasses import dataclass

import feedparser
import requests

UA = "PaperboyLN-AI-Times/1.0 (+https://github.com/Lakshminarayana404/paperboy-ln-ai-times)"
_TAG = re.compile(r"<[^>]+>")


@dataclass
class Story:
    title: str
    link: str
    source: str
    summary: str
    published: str = ""

    def as_prompt_line(self, idx: int) -> str:
        return f"[{idx}] {self.title} | source: {self.source} | {self.summary[:280]}"


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(_TAG.sub(" ", text or ""))).strip()


def parse_feed(raw: bytes | str, limit: int = 15) -> list[Story]:
    parsed = feedparser.parse(raw)
    feed_title = _clean(parsed.feed.get("title", ""))
    stories = []
    for e in parsed.entries[:limit]:
        title = _clean(e.get("title", ""))
        link = e.get("link", "")
        if not title or not link.startswith("http"):
            continue
        source = _clean((e.get("source") or {}).get("title", "")) or feed_title
        # Google News titles end with " - Source"; keep the headline clean.
        if source and title.endswith(f" - {source}"):
            title = title[: -len(source) - 3]
        stories.append(Story(title, link, source, _clean(e.get("summary", "")), e.get("published", "")))
    return stories


def fetch(urls: list[str], limit: int = 15, timeout: int = 15) -> list[Story]:
    """Fetch and merge several feeds, dropping duplicate headlines."""
    seen, out = set(), []
    for url in urls:
        try:
            r = requests.get(url, headers={"User-Agent": UA}, timeout=timeout)
            r.raise_for_status()
            items = parse_feed(r.content, limit)
        except Exception as exc:  # one bad feed must not break the paper
            print(f"  ! feed failed: {url[:80]} ({exc.__class__.__name__})")
            continue
        for s in items:
            key = s.title.lower()[:80]
            if key not in seen:
                seen.add(key)
                out.append(s)
        time.sleep(0.5)  # be polite to feed servers
    return out
