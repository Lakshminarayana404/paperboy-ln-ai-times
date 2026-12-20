# 🗞️ Paperboy LN AI Times

**Your own AI-written newspaper, delivered to your inbox every morning.**

Remember the paperboy who threw the newspaper at your door every morning? Your father read the front page, then the sports page, then the local pages. Paperboy LN AI Times brings that back for a generation that reads on phones: you tell it who you are, and every morning an AI editor puts together a newspaper written **just for you**.

A data engineer gets *The Alex Times: Data Engineer Edition*, with AI world news, startup stories, updates for her Python and Spark skills, US news, sports, and a daily classroom lesson with a quiz.

| Sign up in a minute | Your paper every morning |
|---|---|
| ![Sign-up page](assets/signup-page.png) | ![Sample edition](assets/sample-edition.png) |

> The sample edition above uses test data. Real editions use that morning's news.

---

## How it works

```mermaid
flowchart LR
  A[Sign-up page<br/>GitHub Pages] -->|insert only| B[(Supabase<br/>subscribers)]
  C[GitHub Actions<br/>every hour] --> B
  C --> D[Fetch fresh news<br/>RSS per page]
  D --> E[AI editor<br/>Gemini]
  E -->|picks + summaries<br/>linked to sources| F[Newspaper layout]
  F --> G[Email<br/>Resend]
  G --> H[Reader's inbox<br/>at their local time]
```

1. **Sign up.** The reader enters their name, role, experience, tech stack, the pages they want (up to 6), favourite sport, city, delivery time and time zone.
2. **Confirm.** They get one email to confirm (double opt-in), so nobody can sign up someone else.
3. **Collect.** Every hour a scheduled job finds the readers whose local delivery time has arrived, and pulls fresh stories for each of their pages from public RSS feeds.
4. **Edit.** An AI editor (Google Gemini) picks the 3 stories that matter most to *that* reader and writes a two-sentence summary of each in simple English.
5. **Deliver.** The edition is laid out like a real newspaper and emailed, with an unsubscribe link in every issue.

### The pages

| Page | What's on it |
|---|---|
| AI World News | The biggest AI launches, research and company moves, with photos, "why it matters" and how-it-works diagrams |
| Innovation & Startup Stories | New apps and the people and teams who built them |
| Your Skills Radar | Updates for the reader's own skills and cloud platform (e.g. GCP, Python, LangGraph) |
| Jobs & Industry | Hiring and industry moves for your role |
| US News | Top US news, with a focus on visas and work rules |
| Health & Wellness | Health news and simple wellness ideas |
| Sports | Your favourite sport first, plus the day's biggest news from every sport |
| World Headlines · Business & Markets · Your City · Movies & Entertainment | The rest of the paper |
| 🎓 **Daily Engineering Classroom** (every edition) | One new topic a day from the reader's role and skills: a simple story, an architecture diagram, a request/response or code example, and a quiz you can tap |

## AI design choices

- **The AI can't invent news.** The model only *chooses* from stories we actually fetched, and must answer with each story's index. Picks that don't match a real story are dropped, and every summary links to its original source.
- **Grounded summaries.** The prompt allows only facts from the story text: no new names, numbers or claims.
- **Graceful fallback.** If the AI call fails or hits a rate limit, the reader still gets that page's headlines.
- **Safety notes.** US News, health and business pages carry a "news only, not advice" note.
- **Respect for publishers.** Short summaries with prominent "Read the full story" links. No full articles are copied.

## Tech stack (all free tiers)

| Part | Tool | Cost |
|---|---|---|
| Sign-up site | Static HTML on GitHub Pages | Free |
| Database | Supabase Postgres with row-level security | Free tier |
| Scheduler | GitHub Actions (hourly cron) | Free for public repos |
| AI editor | Google Gemini API (`gemini-2.5-flash`) | Free tier |
| Email | Resend | Free tier (~100 emails/day) |
| Code | Python 3.12, feedparser, Jinja2, requests | Open source |

## Run your own

1. **Supabase:** create a project, then run [`supabase/schema.sql`](supabase/schema.sql) in the SQL editor. Copy the project URL, the `anon` key and the `service_role` key.
2. **Gemini:** get a free API key at [Google AI Studio](https://aistudio.google.com/apikey).
3. **Resend:** create an account and an API key. Verify a domain to send to anyone (without one, Resend only sends to your own address, which is fine for testing).
4. **Website:** put your Supabase URL and `anon` key in [`docs/config.js`](docs/config.js). In GitHub, go to **Settings → Pages → Deploy from branch → `main` / `docs`**.
5. **Secrets:** in **Settings → Secrets and variables → Actions**, add the secrets `GEMINI_API_KEY`, `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` and `RESEND_API_KEY`, and the variables `MAIL_FROM` and `SITE_URL`.
6. **Go:** open **Actions → Deliver newspapers → Run workflow** to test. After that it runs every hour by itself.

Preview an edition on your laptop:

```bash
pip install -r requirements-dev.txt
python -m paperboy.main preview --profile sample/profile_data_engineer.json --offline   # test data, no keys
GEMINI_API_KEY=... python -m paperboy.main preview --profile sample/profile_data_engineer.json  # real news + AI
pytest -q
```

## Privacy and security

- The website can **only add** a sign-up. Row-level security blocks it from reading anyone's data.
- Only the server job (with the secret `service_role` key, stored in GitHub Secrets) reads subscriber profiles.
- We store only what the reader types in the form. Confirm and unsubscribe links use a random secret token.
- No ads, no tracking, no selling data. Unsubscribing stops the paper immediately.

## Roadmap

- [ ] Web archive of past editions
- [ ] WhatsApp / SMS delivery
- [ ] Editions in Telugu, Hindi and other languages
- [ ] "More like this / less like this" feedback that tunes each reader's paper
- [ ] Weekly weekend edition

---

Built by **Lakshmi Narayana**, AI engineer. Open source under the MIT license. Ideas and pull requests welcome.
