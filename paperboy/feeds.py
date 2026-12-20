"""Fetch candidate stories from RSS feeds, with their photos."""
from __future__ import annotations

import html
import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import feedparser
import requests

UA = ("Mozilla/5.0 (compatible; PaperboyLN-AI-Times/1.0; "
      "+https://github.com/Lakshminarayana404/paperboy-ln-ai-times)")
_TAG = re.compile(r"<[^>]+>")
_IMG = re.compile(r"<img[^>]+src=[\"']([^\"']+)[\"']", re.I)
_META = r'<meta[^>]+(?:property|name)=["\']{}["\'][^>]+content=["\']([^"\']+)["\']'


@dataclass
class Story:
    title: str
    link: str
    source: str
    summary: str
    published: str = ""
    image: str = ""

    def as_prompt_line(self, idx: int) -> str:
        pic = "yes" if self.image else "no"
        return f"[{idx}] {self.title} | source: {self.source} | photo: {pic} | {self.summary[:420]}"


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(_TAG.sub(" ", text or ""))).strip()


def _good_image(url: str) -> bool:
    u = (url or "").lower()
    return u.startswith("https://") and not any(x in u for x in ("pixel", "tracking", "1x1", "feedburner", ".gif",
                                                                   "avatar", "gravatar", "logo", "favicon"))


def _bigger(url: str) -> str:
    # BBC thumbnails come at 240px; ask for a larger rendition.
    return re.sub(r"/(?:ace/standard|news)/240/", lambda m: m.group(0).replace("/240/", "/800/"), url)


def _image_of(e) -> str:
    for key in ("media_content", "media_thumbnail"):
        for m in e.get(key) or []:
            if _good_image(m.get("url", "")):
                return _bigger(m["url"])
    for enc in e.get("enclosures") or []:
        if (enc.get("type") or "").startswith("image") and _good_image(enc.get("href", "")):
            return enc["href"]
    for blob in [c.get("value", "") for c in e.get("content") or []] + [e.get("summary", "")]:
        for src in _IMG.findall(blob or ""):
            if _good_image(src):
                return src
    return ""


def parse_feed(raw: bytes | str, limit: int = 15) -> list[Story]:
    parsed = feedparser.parse(raw)
    feed_title = _clean(parsed.feed.get("title", ""))
    stories = []
    for e in parsed.entries[:limit]:
        title = _clean(e.get("title", ""))
        link = e.get("link", "")
        if not title or not link.startswith("http"):
            continue
        source = _clean((e.get("source") or {}).get("title", "")) or feed_title.split(" - ")[0].split("|")[0].strip()
        if source and title.endswith(f" - {source}"):  # Google News: "Headline - Source"
            title = title[: -len(source) - 3]
        body = e.get("summary", "")
        if e.get("content"):
            body = max([c.get("value", "") for c in e["content"]] + [body], key=len)
        summary = _clean(body)
        if summary.startswith(title):  # Google News repeats the headline as the summary
            summary = summary[len(title):].strip(" -–|")
        if source and summary.endswith(source):
            summary = summary[: -len(source)].strip()
        stories.append(Story(title, link, source, summary[:1200], e.get("published", ""), _image_of(e)))
    return stories


def _enrich(s: Story, timeout: int = 8) -> None:
    """Add a photo and a description from the article page (Open Graph tags) when the feed had none."""
    if "news.google.com" in s.link or (s.image and len(s.summary) > 160):
        return
    try:
        r = requests.get(s.link, headers={"User-Agent": UA}, timeout=timeout)
        page = r.text[:300_000]
    except Exception:
        return
    if not s.image:
        m = re.search(_META.format("og:image"), page, re.I) or re.search(_META.format("twitter:image"), page, re.I)
        if m and _good_image(html.unescape(m.group(1))):
            s.image = html.unescape(m.group(1))
    if len(s.summary) < 160:
        m = re.search(_META.format("og:description"), page, re.I) or re.search(_META.format("description"), page, re.I)
        if m:
            s.summary = _clean(m.group(1))[:600] or s.summary


def fetch(urls: list[str], limit: int = 15, timeout: int = 15, enrich_top: int = 12) -> list[Story]:
    """Fetch and merge several feeds (publisher feeds first), drop duplicates, then add photos."""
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
            key = re.sub(r"\W+", " ", s.title.lower())[:70]
            if key not in seen:
                seen.add(key)
                out.append(s)
        time.sleep(0.3)  # be polite to feed servers
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(_enrich, out[:enrich_top]))
    return out
