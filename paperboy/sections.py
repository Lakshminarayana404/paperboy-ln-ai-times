"""The newspaper "pages" a reader can choose, and where each page gets its news.

Direct publisher feeds come first, because they carry real summaries and photos.
Google News searches fill the gaps and personalise by role, tech stack, sport and city.
"""
import re
from urllib.parse import quote_plus

GN = "https://news.google.com/rss"
LOCALE = "hl=en-US&gl=US&ceid=US:en"
BBC = "https://feeds.bbci.co.uk"


def google_news_search(query: str) -> str:
    return f"{GN}/search?q={quote_plus(query)}+when:2d&{LOCALE}"


def google_news_topic(topic: str) -> str:
    return f"{GN}/headlines/section/topic/{topic}?{LOCALE}"


def medium_tag(tag: str) -> str:
    return f"https://medium.com/feed/tag/{tag}"


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


# key -> (page title, emoji, short description shown on the sign-up page)
SECTIONS = {
    "career":        ("Your Field",             "💼", "New concepts and practices in your role and tech stack"),
    "ai":            ("AI Innovation",          "🤖", "New models, tools and research across the AI industry"),
    "immigration":   ("Immigration Watch",      "🛂", "H-1B, OPT/STEM OPT, green card and visa updates"),
    "jobs":          ("Jobs & Industry",        "📈", "Hiring, layoffs and industry moves for your role"),
    "health":        ("Health & Wellness",      "🩺", "Health news and simple wellness ideas"),
    "sports":        ("Sports",                 "🏆", "Your favourite sport"),
    "world":         ("World Headlines",        "🌍", "The main stories of the day"),
    "business":      ("Business & Markets",     "💹", "Economy, companies and markets"),
    "local":         ("Your City",              "🏙️", "News from your city"),
    "entertainment": ("Movies & Entertainment", "🎬", "Movies, shows and culture"),
}

ROLE_TAGS = [
    (("data",), ["data-engineering", "big-data"]),
    (("machine learning", "ml", "ai ", "ai/", "artificial", "llm", "genai"), ["artificial-intelligence", "llm"]),
    (("devops", "sre", "platform", "reliability"), ["devops", "kubernetes"]),
    (("cloud", "architect"), ["cloud-computing", "software-architecture"]),
    (("front", "ui", "react"), ["frontend", "react"]),
    (("security", "cyber"), ["cybersecurity"]),
    (("product",), ["product-management"]),
]

SPORT_FEEDS = {
    "cricket": [f"{BBC}/sport/cricket/rss.xml", "https://www.espncricinfo.com/rss/content/story/feeds/0.xml"],
    "football": [f"{BBC}/sport/football/rss.xml"],
    "soccer": [f"{BBC}/sport/football/rss.xml"],
    "tennis": [f"{BBC}/sport/tennis/rss.xml"],
    "formula 1": [f"{BBC}/sport/formula1/rss.xml"],
    "f1": [f"{BBC}/sport/formula1/rss.xml"],
    "nfl": ["https://www.espn.com/espn/rss/nfl/news"],
    "nba": ["https://www.espn.com/espn/rss/nba/news"],
    "basketball": ["https://www.espn.com/espn/rss/nba/news"],
    "baseball": ["https://www.espn.com/espn/rss/mlb/news"],
}


def section_emoji(key: str, profile: dict) -> str:
    if key == "sports":
        sport = (profile.get("sport") or "").lower()
        return {"cricket": "🏏", "football": "⚽", "soccer": "⚽", "tennis": "🎾", "nba": "🏀", "basketball": "🏀",
                "nfl": "🏈", "baseball": "⚾", "golf": "⛳", "f1": "🏎️", "formula 1": "🏎️"}.get(sport, "🏆")
    return SECTIONS[key][1]


def feeds_for(section: str, profile: dict) -> list[str]:
    """Return RSS feed URLs for one section, personalised with the reader's profile."""
    role = (profile.get("role") or "").strip()
    stack = [s.strip() for s in (profile.get("tech_stack") or "").split(",") if s.strip()][:3]
    if section == "career":
        r = f" {role.lower()} "
        tags = next((t for keys, t in ROLE_TAGS if any(k in r for k in keys)), ["software-engineering", "programming"])
        tags += [slug(s) for s in stack[:2]]
        terms = " OR ".join(f'"{t}"' for t in ([role] + stack) if t) or "software engineering"
        return [medium_tag(t) for t in tags] + [google_news_search(terms)]
    if section == "ai":
        return [
            "https://techcrunch.com/category/artificial-intelligence/feed/",
            "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
            "https://venturebeat.com/category/ai/feed/",
            "https://www.technologyreview.com/topic/artificial-intelligence/feed",
            google_news_search('"AI model" OR "AI agents" OR LLM launch'),
        ]
    if section == "immigration":
        return [
            google_news_search('H-1B OR "H1B" OR USCIS OR "STEM OPT"'),
            google_news_search('"green card" OR "visa bulletin" OR "EB-2" OR "EB-3"'),
        ]
    if section == "jobs":
        return [google_news_search(f'"{role or "tech"}" hiring OR layoffs OR jobs'),
                "https://techcrunch.com/category/startups/feed/"]
    if section == "health":
        return [f"{BBC}/news/health/rss.xml", google_news_topic("HEALTH")]
    if section == "sports":
        sport = (profile.get("sport") or "").strip().lower()
        return SPORT_FEEDS.get(sport, [f"{BBC}/sport/rss.xml", "https://www.espn.com/espn/rss/news"]) + \
            [google_news_search(f"{sport or 'sports'} news")]
    if section == "world":
        return [f"{BBC}/news/world/rss.xml", google_news_topic("WORLD")]
    if section == "business":
        return [f"{BBC}/news/business/rss.xml", google_news_topic("BUSINESS")]
    if section == "local":
        city = (profile.get("city") or "").strip()
        return [google_news_search(f'"{city}" news')] if city else []
    if section == "entertainment":
        return [f"{BBC}/news/entertainment_and_arts/rss.xml", google_news_topic("ENTERTAINMENT")]
    return []


# Sections where the newspaper must say "news only, not advice".
ADVICE_DISCLAIMERS = {
    "immigration": "News only, not legal advice. Check uscis.gov or talk to your attorney before acting.",
    "health": "News only, not medical advice. Talk to your doctor about your own health.",
    "business": "News only, not financial advice.",
}

# Pages that get a "Learn in 2 minutes" explainer box.
EXPLAINER_PAGES = {"career", "ai"}
