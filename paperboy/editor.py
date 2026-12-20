"""The AI editor: picks the stories that matter to this reader and explains them in simple English.

Uses the Google Gemini API (free tier). The model only chooses from real stories we fetched and
must return their index, so every story links to a real source. It never invents news.
For each page it writes a lead story (with "why it matters", a real-world example and, for tech
stories, a step-by-step flow diagram), two more stories, quick bites, and an optional explainer.
"""
from __future__ import annotations

import json
import os
import threading
import time

import requests

from .feeds import Story

_LOCK = threading.Lock()
API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

PROMPT = """You are the editor of a friendly personal morning newspaper, like a good Indian daily
(Eenadu, Sakshi) but in very simple English. Readers are busy; every story must be useful.

Reader: {name}, {role}, {exp} years of experience. Tech stack: {stack}.
Page: "{page}" ({desc}).

Below are today's candidate stories, each with an index in brackets. "photo: yes" means it has a picture.
Choose the best stories for THIS reader. Prefer real, important news with substance (launches, decisions,
numbers, how-tos, deep dives) over opinion, listicles, ads, clickbait and small updates.
Prefer stories with a photo for the lead and main stories.

Write in simple English: short sentences, everyday words, explain any jargon in a few words.
Only use facts from the candidate text. Never add numbers, names or claims that are not there.
"example" and "flow" may illustrate the idea in general terms, but must not invent facts about the news.
{page_rules}

Return JSON only, in this shape:
{{
  "brief": "one sentence that sums up this page today",
  "lead": {{
    "index": 0,
    "headline": "strong, clear headline, max 12 words",
    "kicker": "2-4 word label above the headline, e.g. BIG LAUNCH",
    "summary": "3-4 sentences: what happened, who, and the key details",
    "why": "1-2 sentences: why this matters to {first}, as a {role}",
    "example": "1-2 sentences: a simple real-world example or analogy that makes it click",
    "flow": ["3 to 5 very short steps (max 5 words each) showing how it works; empty list if not a process"]
  }},
  "stories": [
    {{"index": 1, "headline": "max 12 words", "summary": "2-3 sentences", "why": "1 sentence why it matters"}}
  ],
  "quick": [
    {{"index": 2, "line": "one sentence news bite"}}
  ],
  "explainer": {explainer_spec}
}}
"stories" must have exactly {n_main} items and "quick" up to {n_quick} items. Do not reuse an index.

Candidates:
{candidates}
"""

EXPLAINER = ('{"title": "Learn in 2 minutes: <one concept from today\'s stories>", '
             '"body": "3-4 simple sentences explaining the concept for a beginner", '
             '"steps": ["3-4 short steps or parts of the concept"]}')


class Editor:
    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        self.model = model or os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
        self._resolved = False
        self._no_thinking = True  # fast mode; switched off if the model rejects it
        self._tried: set[str] | None = None
        self._queue: list[str] = []
        self.dead = False  # set when no model has quota left, so the rest of the paper skips the AI quickly

    def _models(self) -> list[str]:
        """All 'flash' models this key can use, newest first (full models before lite ones)."""
        r = requests.get("https://generativelanguage.googleapis.com/v1beta/models",
                         params={"key": self.api_key, "pageSize": 200}, timeout=30)
        r.raise_for_status()
        names = [m["name"].split("/", 1)[1] for m in r.json().get("models", [])
                 if "generateContent" in m.get("supportedGenerationMethods", [])]
        bad = ("image", "tts", "live", "audio", "thinking", "exp", "preview", "embedding")
        flash = [n for n in names if "flash" in n and not any(b in n for b in bad)]
        ver = lambda n: [int(x) if x.isdigit() else 0 for x in n.replace("-", ".").split(".")]
        flash.sort(key=lambda n: ("lite" in n, [-v for v in ver(n)]))
        return flash or names

    def _pick_model(self) -> str:
        models = self._models()
        if not models:
            raise RuntimeError("No Gemini model with generateContent is available for this API key")
        print(f"  using Gemini model: {models[0]}")
        return models[0]

    def _next_model(self) -> bool:
        """Switch to the next available model when this one is out of quota. Returns False if none left."""
        with _LOCK:
            if self._tried is None:
                self._tried = {self.model}
                self._queue = [m for m in self._models() if m != self.model]
            while self._queue:
                m = self._queue.pop(0)
                if m not in self._tried:
                    self._tried.add(m)
                    print(f"  ! {self.model} is out of quota; switching to {m}")
                    self.model = m
                    return True
            return False

    def edit_page(self, profile: dict, page: str, desc: str, stories: list[Story],
                  n_main: int = 2, n_quick: int = 3, explainer: bool = False, rules: str = "") -> dict:
        if not stories:
            return {"brief": "", "lead": None, "stories": [], "quick": [], "explainer": None}
        name = profile.get("name") or "Reader"
        prompt = PROMPT.format(
            name=name, first=name.split()[0].title(),
            role=profile.get("role") or "professional",
            exp=profile.get("experience_years") or "several",
            stack=profile.get("tech_stack") or "not specified",
            page=page, desc=desc, n_main=n_main, n_quick=n_quick,
            explainer_spec=EXPLAINER if explainer else "null",
            page_rules=rules,
            candidates="\n".join(s.as_prompt_line(i) for i, s in enumerate(stories[:20])),
        )
        return self._validate(self._call(prompt), stories, n_main, n_quick)

    def _call(self, prompt: str) -> dict:
        if self.dead:
            raise RuntimeError("AI quota used up for today")
        last = ""
        for attempt in range(6):
            model = self.model
            cfg = {"temperature": 0.4, "responseMimeType": "application/json"}
            if self._no_thinking:
                cfg["thinkingConfig"] = {"thinkingBudget": 0}
            body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": cfg}
            try:
                r = requests.post(API.format(model=model), params={"key": self.api_key}, json=body, timeout=120)
            except requests.exceptions.Timeout:
                last = "timeout"
                continue
            if r.ok:
                parts = r.json()["candidates"][0]["content"]["parts"]
                text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
                return json.loads(text)
            last = f"{r.status_code} {r.text[:300]}"
            print(f"  · Gemini {model}: {last[:200]}")
            if r.status_code == 404 and not self._resolved:  # model renamed or retired: find one that exists
                self.model, self._resolved = self._pick_model(), True
            elif r.status_code == 400 and self._no_thinking:  # model doesn't accept the fast-mode setting
                self._no_thinking = False
            elif r.status_code == 429 and ("PerDay" in r.text or "per day" in r.text.lower()
                                           or "RESOURCE_EXHAUSTED" in r.text and attempt >= 1):
                if model == self.model and not self._next_model():
                    self.dead = True
                    raise RuntimeError("AI quota used up for today on every model")
            elif r.status_code in (429, 500, 503):  # per-minute limit or busy: wait and retry
                time.sleep(15 * (attempt + 1))
            else:
                r.raise_for_status()
        raise RuntimeError(f"Gemini failed after 6 tries: {last[:200]}")

    @staticmethod
    def _validate(data: dict, stories: list[Story], n_main: int, n_quick: int) -> dict:
        """Keep only picks that point at a real fetched story; attach the real link, source and photo."""
        data = data or {}
        used: set[int] = set()

        def real(pick) -> Story | None:
            i = (pick or {}).get("index") if isinstance(pick, dict) else None
            if not isinstance(i, int) or not 0 <= i < len(stories) or i in used:
                return None
            used.add(i)
            return stories[i]

        def text(v, limit):
            return str(v or "").strip()[:limit]

        lead = None
        s = real(data.get("lead"))
        if s:
            p = data["lead"]
            flow = [text(x, 60) for x in (p.get("flow") or []) if str(x).strip()][:5]
            lead = {"headline": text(p.get("headline") or s.title, 140), "kicker": text(p.get("kicker"), 30).upper(),
                    "summary": text(p.get("summary") or s.summary, 700), "why": text(p.get("why"), 300),
                    "example": text(p.get("example"), 300), "flow": flow if len(flow) >= 3 else [],
                    "link": s.link, "source": s.source, "image": s.image}
        main = []
        for p in data.get("stories") or []:
            s = real(p)
            if s:
                main.append({"headline": text(p.get("headline") or s.title, 140),
                             "summary": text(p.get("summary"), 500), "why": text(p.get("why"), 240),
                             "link": s.link, "source": s.source, "image": s.image})
            if len(main) == n_main:
                break
        quick = []
        for p in data.get("quick") or []:
            s = real(p)
            if s:
                quick.append({"line": text(p.get("line") or s.title, 240), "link": s.link, "source": s.source})
            if len(quick) == n_quick:
                break
        if not lead and main:  # promote the first story if the lead pick was invalid
            lead = {**main.pop(0), "kicker": "", "example": "", "flow": []}
        ex = data.get("explainer")
        explainer = None
        if isinstance(ex, dict) and ex.get("title") and ex.get("body"):
            explainer = {"title": text(ex["title"], 120), "body": text(ex["body"], 600),
                         "steps": [text(x, 80) for x in (ex.get("steps") or []) if str(x).strip()][:4]}
        return {"brief": text(data.get("brief"), 300), "lead": lead, "stories": main,
                "quick": quick, "explainer": explainer}


class OfflineEditor(Editor):
    """No-AI fallback for tests and when the AI is down: a clean layout from the stories as they are."""

    def edit_page(self, profile, page, desc, stories, n_main=2, n_quick=3, explainer=False, rules=""):
        # Put stories with photos and real summaries first, so the page still looks like a newspaper.
        ranked = sorted(stories[:20], key=lambda s: (not s.image, len(s.summary) < 80))

        def short(t, n):
            t = t.strip()
            return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "…"

        items = [{"headline": s.title, "summary": short(s.summary, 360), "why": "", "link": s.link,
                  "source": s.source, "image": s.image} for s in ranked]
        lead = {**items[0], "kicker": "", "example": "", "flow": []} if items else None
        return {"brief": f"Today's top stories from {page}.", "lead": lead,
                "stories": items[1:1 + n_main],
                "quick": [{"line": i["headline"], "link": i["link"], "source": i["source"]}
                          for i in items[1 + n_main:1 + n_main + n_quick]],
                "explainer": None}
