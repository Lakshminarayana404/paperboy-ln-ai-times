"""The AI editor: picks the stories that matter to this reader and writes short, plain-English summaries.

Uses the Google Gemini API (free tier). The model only chooses from real stories we fetched and
must return their index, so every summary links to a real source. It never invents news.
"""
from __future__ import annotations

import json
import os
import time

import requests

from .feeds import Story

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

PROMPT = """You are the editor of a personal morning newspaper.

Reader: {name}, {role}, {exp} years of experience. Tech stack: {stack}.
Page: "{page}" ({desc}).

Below are today's candidate stories, each with an index in brackets.
Pick the {n} stories most useful or interesting for THIS reader. Prefer concrete news over opinion,
and skip duplicates, ads and clickbait.

For each pick, write:
- "headline": a clear headline, at most 12 words
- "summary": 2 short sentences in simple English: what happened, and why it matters to this reader
Only use facts that appear in the candidate text. Do not add numbers, names or claims that are not there.

Also write "brief": one sentence that sums up this page today.

Return JSON only:
{{"brief": "...", "stories": [{{"index": 0, "headline": "...", "summary": "..."}}]}}

Candidates:
{candidates}
"""


class Editor:
    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        self.model = model or os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
        self._resolved = False

    def _pick_model(self) -> str:
        """If the configured model isn't available for this key, choose the newest 'flash' model that is."""
        r = requests.get("https://generativelanguage.googleapis.com/v1beta/models",
                         params={"key": self.api_key, "pageSize": 200}, timeout=30)
        r.raise_for_status()
        names = [m["name"].split("/", 1)[1] for m in r.json().get("models", [])
                 if "generateContent" in m.get("supportedGenerationMethods", [])]
        bad = ("lite", "image", "tts", "live", "audio", "thinking", "exp", "preview", "embedding")
        flash = [n for n in names if "flash" in n and not any(b in n for b in bad)] or \
                [n for n in names if "flash" in n] or names
        if not flash:
            raise RuntimeError("No Gemini model with generateContent is available for this API key")
        flash.sort(key=lambda n: [int(x) if x.isdigit() else 0 for x in n.replace("-", ".").split(".")], reverse=True)
        print(f"  using Gemini model: {flash[0]}")
        return flash[0]

    def edit_page(self, profile: dict, page: str, desc: str, stories: list[Story], n: int = 3) -> dict:
        if not stories:
            return {"brief": "", "stories": []}
        prompt = PROMPT.format(
            name=profile.get("name", "Reader"),
            role=profile.get("role", "professional"),
            exp=profile.get("experience_years") or "several",
            stack=profile.get("tech_stack") or "not specified",
            page=page, desc=desc, n=n,
            candidates="\n".join(s.as_prompt_line(i) for i, s in enumerate(stories[:25])),
        )
        data = self._call(prompt)
        return self._validate(data, stories, n)

    def _call(self, prompt: str) -> dict:
        body = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.3, "responseMimeType": "application/json"},
        }
        for attempt in range(3):
            try:
                r = requests.post(API.format(model=self.model), params={"key": self.api_key}, json=body, timeout=150)
            except requests.exceptions.Timeout:
                if attempt == 2:
                    raise
                continue
            if r.status_code == 404 and not self._resolved:  # model renamed or retired: find one that exists
                self.model, self._resolved = self._pick_model(), True
                continue
            if r.status_code == 429:  # free-tier rate limit: wait and retry
                time.sleep(20 * (attempt + 1))
                continue
            r.raise_for_status()
            text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(text)
        raise RuntimeError("Gemini rate limit: gave up after 3 tries")

    @staticmethod
    def _validate(data: dict, stories: list[Story], n: int) -> dict:
        """Keep only picks that point at a real fetched story; attach the real link and source."""
        out, used = [], set()
        for pick in (data or {}).get("stories", []):
            i = pick.get("index")
            if not isinstance(i, int) or not 0 <= i < len(stories) or i in used:
                continue
            used.add(i)
            s = stories[i]
            out.append({
                "headline": str(pick.get("headline") or s.title)[:140],
                "summary": str(pick.get("summary") or "")[:500],
                "link": s.link,
                "source": s.source,
            })
            if len(out) == n:
                break
        return {"brief": str((data or {}).get("brief", ""))[:300], "stories": out}


class OfflineEditor(Editor):
    """No-AI fallback for tests and dry runs: takes the first stories as they are."""

    def edit_page(self, profile, page, desc, stories, n=3):
        picks = [{"headline": s.title, "summary": s.summary[:220], "link": s.link, "source": s.source}
                 for s in stories[:n]]
        return {"brief": f"Today's top {len(picks)} from {page}.", "stories": picks}
