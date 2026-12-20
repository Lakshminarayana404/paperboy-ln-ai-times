from datetime import datetime
from zoneinfo import ZoneInfo

from paperboy import render
from paperboy.editor import Editor
from paperboy.feeds import Story, parse_feed
from paperboy.main import FIXTURES, build_pages
from paperboy.editor import OfflineEditor
from paperboy.sections import SECTIONS, feeds_for

PROFILE = {"name": "alex rivera", "role": "Data Engineer", "tech_stack": "Python, Spark",
           "sections": ["career", "ai", "immigration", "sports"], "sport": "cricket"}


def test_parse_feed_strips_source_suffix():
    stories = parse_feed((FIXTURES / "ai.xml").read_bytes())
    assert stories and not stories[0].title.endswith("AI Daily")
    assert stories[0].source == "AI Daily"


def test_every_section_has_feeds_or_needs_input():
    for key in SECTIONS:
        urls = feeds_for(key, {**PROFILE, "city": "Phoenix"})
        assert urls and all(u.startswith("https://") for u in urls), key


def test_editor_drops_invented_or_duplicate_picks():
    stories = [Story("A", "https://a", "S1", "x"), Story("B", "https://b", "S2", "y")]
    data = {"brief": "b", "lead": {"index": 9, "headline": "fake lead"},
            "stories": [{"index": 1, "headline": "H", "summary": "s"},
                        {"index": 1, "headline": "dup"}, {"index": 9, "headline": "fake"},
                        {"index": "0", "headline": "bad type"}],
            "quick": [{"index": 1, "line": "dup"}, {"index": 0, "line": "ok"}]}
    out = Editor._validate(data, stories, 2, 3)
    assert out["lead"]["link"] == "https://b"  # invalid lead replaced by the first real story
    assert out["stories"] == []
    assert [q["link"] for q in out["quick"]] == ["https://a"]


def test_flow_diagram_needs_three_steps():
    stories = [Story("A", "https://a", "S1", "x")]
    out = Editor._validate({"lead": {"index": 0, "headline": "H", "flow": ["one", "two"]}}, stories, 2, 3)
    assert out["lead"]["flow"] == []


def test_offline_edition_renders_with_disclaimer_and_name():
    pages = build_pages(PROFILE, OfflineEditor(), offline=True)
    html = render.render(PROFILE, pages, datetime(2026, 12, 21, 8, tzinfo=ZoneInfo("America/Phoenix")))
    assert "The Alex Times" in html
    assert "Your Skills Radar" in html and "US News" in html
    assert "not legal advice" in html
    assert "<script" not in html.lower()


def test_html_is_escaped():
    lead = {"headline": "<script>alert(1)</script>", "summary": "s", "link": "https://x", "source": "S",
            "image": "", "kicker": "", "why": "", "example": "", "flow": []}
    pages = [{"key": "ai", "title": "T", "emoji": "🤖", "brief": "<b>x</b>", "disclaimer": None,
              "lead": lead, "stories": [], "quick": [], "explainer": None}]
    html = render.render(PROFILE, pages, datetime(2026, 12, 21))
    assert "<script>alert(1)" not in html


from datetime import date
from paperboy import classroom
from paperboy.sections import plan_pages


def test_tech_readers_get_ai_startups_and_skills_pages_first():
    keys = plan_pages({"role": "AI Engineer", "tech_stack": "Python, GCP", "sections": ["sports", "immigration"]})
    assert keys == ["ai", "startups", "career", "immigration", "sports"]
    assert plan_pages({"role": "Teacher", "sections": ["sports"]}) == ["sports"]


def test_classroom_moves_to_a_new_topic_each_day():
    p = {"role": "AI Engineer", "tech_stack": "Python, GCP, LangGraph", "created_at": "2026-12-20T10:00:00+00:00"}
    t1, nxt, day = classroom.topic_for(p, date(2026, 12, 20))
    t2, _, day2 = classroom.topic_for(p, date(2026, 12, 21))
    assert day == 1 and day2 == 2 and t1 != t2 and nxt == t2


def test_lesson_validation_and_quiz_links():
    data = {"title": "T", "concept": "C",
            "diagram": {"title": "D", "nodes": [{"id": "A", "label": "Client"}, {"id": "B", "label": "API [x]"},
                                                {"id": "C", "label": "DB"}],
                        "edges": [{"from": "A", "to": "B", "label": "HTTP"}, {"from": "B", "to": "Z"}]},
            "quiz": [{"q": "Q?", "options": ["a", "b", "c", "d"], "answer": 2, "why": "w"},
                     {"q": "bad", "options": ["a"], "answer": 0}]}
    L = classroom.validate(data, "https://site.example")
    assert L["diagram_url"].startswith("https://mermaid.ink/img/")
    assert len(L["quiz"]) == 1 and L["quiz"][0]["links"][2].startswith("https://site.example/answer.html#")
    import base64
    code = base64.urlsafe_b64decode(L["diagram_url"].split("/img/")[1].split("?")[0] + "==").decode()
    assert "B -->" not in code.split("A -->")[0] and "Z" not in code and "[x]" not in code
