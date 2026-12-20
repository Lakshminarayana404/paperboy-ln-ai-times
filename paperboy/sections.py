"""The newspaper "pages" a reader can choose, where each page gets its news, and how the AI edits it.

Direct publisher feeds come first, because they carry real summaries and photos.
Google News searches fill the gaps and personalise by role, skills, sport and city.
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


# key -> (page title, emoji, short description). The key "immigration" is kept for existing sign-ups.
SECTIONS = {
    "ai":            ("AI World News",                "🤖", "The biggest AI news: new models, launches and research"),
    "startups":      ("Innovation & Startup Stories", "🚀", "New apps, startups and the people and teams who built them"),
    "career":        ("Your Skills Radar",            "🛠️", "Updates for your skills, cloud platform and tools"),
    "jobs":          ("Jobs & Industry",              "📈", "Hiring, layoffs and industry moves for your role"),
    "immigration":   ("US News",                      "🇺🇸", "Top US news: visas, work rules, policy and the economy"),
    "health":        ("Health & Wellness",            "🩺", "Health news and simple wellness ideas"),
    "sports":        ("Sports",                       "🏆", "Your favourite sport plus the day's biggest sports news"),
    "world":         ("World Headlines",              "🌍", "The main stories of the day"),
    "business":      ("Business & Markets",           "💹", "Economy, companies and markets"),
    "local":         ("Your City",                    "🏙️", "News from your city"),
    "entertainment": ("Movies & Entertainment",       "🎬", "Movies, shows and culture"),
}
PAGE_ORDER = list(SECTIONS)  # pages are printed in this order
TECH_PAGES = {"ai", "startups", "career", "jobs"}
EXPLAINER_PAGES = {"ai"}  # a short "Learn in 2 minutes" box; the full lesson is the Classroom page

TECH_WORDS = ("engineer", "developer", "programmer", "architect", "data", " ai", "ml", "devops", "sre", "cloud",
              "software", " it ", "tech", "analyst", "scientist", " qa", "test", "security", "admin", "product")


def is_tech(profile: dict) -> bool:
    role = f" {(profile.get('role') or '').lower()} "
    return bool((profile.get("tech_stack") or "").strip()) or any(w in role for w in TECH_WORDS)


def plan_pages(profile: dict, max_pages: int = 6) -> list[str]:
    """Tech readers always get AI news, startup stories and their skills page first; then their own picks."""
    chosen = [s for s in profile.get("sections") or [] if s in SECTIONS]
    if is_tech(profile):
        chosen = ["ai", "startups", "career"] + chosen
    keys: list[str] = []
    for k in sorted(set(chosen), key=PAGE_ORDER.index):
        keys.append(k)
    return keys[:max_pages]


ROLE_TAGS = [
    (("data",), ["data-engineering"]),
    (("machine learning", " ml", " ai ", "ai/", "artificial", "llm", "genai"), ["artificial-intelligence"]),
    (("devops", "sre", "platform", "reliability"), ["devops"]),
    (("cloud", "architect"), ["cloud-computing"]),
    (("front", "ui", "react"), ["frontend"]),
    (("security", "cyber"), ["cybersecurity"]),
    (("product",), ["product-management"]),
]

# Official blogs and release notes for common skills.
SKILL_FEEDS = {
    "gcp": ["https://cloudblog.withgoogle.com/rss/"],
    "google cloud": ["https://cloudblog.withgoogle.com/rss/"],
    "vertex": ["https://cloudblog.withgoogle.com/rss/"],
    "aws": ["https://aws.amazon.com/blogs/aws/feed/"],
    "azure": ["https://azure.microsoft.com/en-us/blog/feed/"],
    "python": ["https://realpython.com/atom.xml", "https://blog.python.org/feeds/posts/default"],
    "langgraph": ["https://blog.langchain.dev/rss/"],
    "langchain": ["https://blog.langchain.dev/rss/"],
    "kubernetes": ["https://kubernetes.io/feed.xml"],
    "docker": ["https://www.docker.com/blog/feed/"],
    "react": ["https://react.dev/rss.xml"],
    "kafka": ["https://www.confluent.io/rss.xml"],
    "postman": ["https://blog.postman.com/feed/"],
    "spark": ["https://www.databricks.com/feed"],
    "databricks": ["https://www.databricks.com/feed"],
    "openai": ["https://openai.com/news/rss.xml"],
    "github": ["https://github.blog/feed/"],
}

SPORT_FEEDS = {
    "cricket": [f"{BBC}/sport/cricket/rss.xml", "https://www.espncricinfo.com/rss/content/story/feeds/0.xml"],
    "football": [f"{BBC}/sport/football/rss.xml"],
    "soccer": [f"{BBC}/sport/football/rss.xml"],
    "tennis": [f"{BBC}/sport/tennis/rss.xml"],
    "formula 1": [f"{BBC}/sport/formula1/rss.xml"],
    "f1": [f"{BBC}/sport/formula1/rss.xml"],
    "nfl": ["https://www.espn.com/espn/rss/nfl/news"],
    "american football": ["https://www.espn.com/espn/rss/nfl/news"],
    "nba": ["https://www.espn.com/espn/rss/nba/news"],
    "basketball": ["https://www.espn.com/espn/rss/nba/news"],
    "baseball": ["https://www.espn.com/espn/rss/mlb/news"],
}


def skills(profile: dict) -> list[str]:
    return [s.strip() for s in (profile.get("tech_stack") or "").split(",") if s.strip()][:5]


def section_emoji(key: str, profile: dict) -> str:
    return SECTIONS[key][1]


def feeds_for(section: str, profile: dict) -> list[str]:
    """Return RSS feed URLs for one section, personalised with the reader's profile."""
    role = (profile.get("role") or "").strip()
    stack = skills(profile)
    if section == "career":
        urls: list[str] = []
        for s in stack:
            for key, feeds in SKILL_FEEDS.items():
                if key in s.lower():
                    urls += [f for f in feeds if f not in urls]
        r = f" {role.lower()} "
        tags = next((t for keys, t in ROLE_TAGS if any(k in r for k in keys)), ["software-engineering"])
        urls += [medium_tag(slug(s)) for s in stack[:3]] + [medium_tag(t) for t in tags]
        terms = " OR ".join(f'"{t}"' for t in stack[:4]) or f'"{role or "software engineering"}"'
        return urls + [google_news_search(f"({terms}) update OR release OR launch")]
    if section == "ai":
        return [
            "https://techcrunch.com/category/artificial-intelligence/feed/",
            "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
            "https://www.technologyreview.com/topic/artificial-intelligence/feed",
            google_news_search('"AI model" OR "AI agents" OR OpenAI OR Anthropic OR Gemini launch'),
        ]
    if section == "startups":
        return [
            "https://techcrunch.com/category/startups/feed/",
            "https://hnrss.org/show?points=150",
            "https://www.producthunt.com/feed",
            "https://yourstory.com/feed",
            google_news_search("AI startup founders built OR launches app"),
        ]
    if section == "jobs":
        return [google_news_search(f'"{role or "tech"}" hiring OR layoffs OR jobs'),
                google_news_search("tech jobs market hiring")]
    if section == "immigration":
        return [
            google_news_search('H-1B OR USCIS OR "STEM OPT" OR "work permit"'),
            google_news_search('"green card" OR "visa bulletin" OR visa policy'),
            f"{BBC}/news/world/us_and_canada/rss.xml",
            google_news_topic("NATION"),
        ]
    if section == "health":
        return [f"{BBC}/news/health/rss.xml", google_news_topic("HEALTH")]
    if section == "sports":
        sport = (profile.get("sport") or "").strip().lower()
        return SPORT_FEEDS.get(sport, []) + [f"{BBC}/sport/rss.xml", "https://www.espn.com/espn/rss/news",
                                             google_news_topic("SPORTS")] + \
            ([google_news_search(f"{sport} news")] if sport else [])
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


GENERAL_RULES = ("This is NOT a tech page: do not mention the reader's job or tech stack. \"why\" should say why it "
                 "matters to an ordinary person (money, safety, family, daily life, or why fans care). \"flow\" must "
                 "be [] unless the story is a real step-by-step process (like a law or application process).")


def rules_for(section: str, profile: dict) -> str:
    """Extra editing rules for one page."""
    stack = ", ".join(skills(profile)) or "their tools"
    if section == "ai":
        return ("Pick the most important AI news of the day worldwide: big model launches, major company moves, "
                "research breakthroughs, rules and safety. Give the lead a \"flow\" if it explains how something "
                "works, and make \"why\" practical for the reader's job.")
    if section == "startups":
        return ("Pick stories about NEW products and the people or teams who built them: startups, new AI apps "
                "(assistants you talk to that do the work, coding tools, agents), funding with a clear product, and "
                "success stories. In each summary say who built it, where they are based (city/country) if the text "
                "says so, what problem it solves and who it helps. Use kickers like STARTUP STORY, NEW APP, "
                "SUCCESS STORY. Skip pure funding numbers with no product story. The lead's \"flow\" shows how the "
                "product works for a user.")
    if section == "career":
        return (f"The reader's skills are: {stack}. Pick practical updates about THESE skills: new releases, new "
                "features, cloud platform announcements, deprecations, best practices and how-to guides. Cover "
                "different skills where possible. The kicker names the skill, e.g. GCP UPDATE or PYTHON TIP. "
                "\"why\" is practical for the reader's daily work; the lead gets a \"flow\" if it is a process.")
    if section == "jobs":
        return "Pick hiring, layoffs, salary and skills-in-demand news useful for someone in this role."
    if section == "immigration":
        return ("This page is called US News. When such stories exist, about two out of three picks should be about "
                "visas, work permits, green cards, citizenship, travel rules or immigration courts and fees; fill the "
                "rest with the biggest US news of the day. Write neutrally for any reader: never assume the reader's "
                "nationality or visa status, and never mention it. " + GENERAL_RULES)
    if section == "sports":
        fav = (profile.get("sport") or "").strip()
        lead = f"The reader's favourite sport is {fav}: give it the lead if there is a strong story, but " if fav else ""
        return (lead + "this page must cover the biggest news from ANY sport today (NFL and the Super Bowl, NBA, "
                "cricket, football/soccer, F1, tennis, the Olympics and more). Mix different sports; do not fill the "
                "page with one sport. " + GENERAL_RULES)
    return GENERAL_RULES


# Sections where the newspaper must say "news only, not advice".
ADVICE_DISCLAIMERS = {
    "immigration": "News only, not legal advice. For your own case, check official sources or talk to an attorney.",
    "health": "News only, not medical advice. Talk to your doctor about your own health.",
    "business": "News only, not financial advice.",
}
