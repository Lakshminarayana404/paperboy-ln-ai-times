"""Small clients for Supabase (subscribers) and Resend (email)."""
from __future__ import annotations

import os
from datetime import date

import requests


class Subscribers:
    """Reads and updates subscribers with the Supabase service key (server side only)."""

    def __init__(self):
        self.url = os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1/subscribers"
        key = os.environ["SUPABASE_SERVICE_KEY"]
        self.h = {"apikey": key, "Content-Type": "application/json"}
        if not key.startswith("sb_"):  # legacy JWT keys also go in the Authorization header
            self.h["Authorization"] = f"Bearer {key}"

    def with_status(self, status: str) -> list[dict]:
        r = requests.get(self.url, headers=self.h, params={"status": f"eq.{status}", "select": "*"}, timeout=30)
        r.raise_for_status()
        return r.json()

    def mark(self, sub_id: str, **fields):
        r = requests.patch(self.url, headers=self.h, params={"id": f"eq.{sub_id}"}, json=fields, timeout=30)
        r.raise_for_status()

    def mark_sent(self, sub_id: str, day: date):
        self.mark(sub_id, last_sent_on=day.isoformat())


class Mailer:
    """Sends email through Resend (free tier: about 100 emails a day)."""

    def __init__(self):
        self.key = os.environ["RESEND_API_KEY"]
        self.sender = os.environ.get("MAIL_FROM", "Paperboy LN AI Times <onboarding@resend.dev>")

    def send(self, to: str, subject: str, html: str, unsubscribe_url: str | None = None):
        headers = {"List-Unsubscribe": f"<{unsubscribe_url}>"} if unsubscribe_url else {}
        r = requests.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {self.key}"},
            json={"from": self.sender, "to": [to], "subject": subject, "html": html, "headers": headers},
            timeout=30,
        )
        if not r.ok:  # show Resend's reason without printing the reader's address
            raise RuntimeError(f"Resend {r.status_code}: {r.text[:300]}")
