"""The newspaper "pages" a reader can choose, and where each page gets its news."""
from urllib.parse import quote_plus

GN = "https://news.google.com/rss"
LOCALE = "hl=en-US&gl=US&ceid=US:en"


def google_news_search(query: str) -> str:
    return f"{GN}/search?q={quote_plus(query)}+when:2d&{LOCALE}"


def google_news_topic(topic: str) -> str:
    return f"{GN}/headlines/section/topic/{topic}?{LOCALE}"


# key -> (page title, short description shown on the sign-up page)
SECTIONS = {
    "career":        ("Your Field",            "New concepts and practices in your role and tech stack"),
    "ai":            ("AI Innovation",         "New models, tools and research across the AI industry"),
    "immigration":   ("Immigration Watch",     "H-1B, OPT/STEM OPT, green card and visa updates"),
    "jobs":          ("Jobs & Industry",       "Hiring, layoffs and industry moves for your role"),
    "health":        ("Health & Wellness",     "Health news and simple wellness ideas"),
    "sports":        ("Sports",                "Your favourite sport"),
    "world":         ("World Headlines",       "The main stories of the day"),
    "business":      ("Business & Markets",    "Economy, companies and markets"),
    "local":         ("Your City",             "News from your city"),
    "entertainment": ("Movies & Entertainment", "Movies, shows and culture"),
}


def feeds_for(section: str, profile: dict) -> list[str]:
    """Return RSS feed URLs for one section, personalised with the reader's profile."""
    role = (profile.get("role") or "").strip()
    stack = [s.strip() for s in (profile.get("tech_stack") or "").split(",") if s.strip()][:3]
    if section == "career":
        terms = " OR ".join(f'"{t}"' for t in ([role] + stack) if t) or "software engineering"
        return [google_news_search(terms)]
    if section == "ai":
        return [
            google_news_search('"artificial intelligence" OR LLM OR "AI model" OR "AI agents"'),
            "https://hnrss.org/newest?q=AI&points=150",
        ]
    if section == "immigration":
        return [google_news_search('H-1B OR USCIS OR "STEM OPT" OR "green card" OR "visa bulletin"')]
    if section == "jobs":
        return [google_news_search(f'"{role or "tech"}" hiring OR layoffs OR jobs')]
    if section == "health":
        return [google_news_topic("HEALTH")]
    if section == "sports":
        sport = (profile.get("sport") or "sports").strip()
        return [google_news_search(f"{sport} news")]
    if section == "world":
        return [google_news_topic("WORLD")]
    if section == "business":
        return [google_news_topic("BUSINESS")]
    if section == "local":
        city = (profile.get("city") or "").strip()
        return [google_news_search(f'"{city}" news')] if city else []
    if section == "entertainment":
        return [google_news_topic("ENTERTAINMENT")]
    return []


# Sections where the newspaper must say "news only, not advice".
ADVICE_DISCLAIMERS = {
    "immigration": "News only, not legal advice. Check uscis.gov or talk to your attorney before acting.",
    "health": "News only, not medical advice. Talk to your doctor about your own health.",
    "business": "News only, not financial advice.",
}
