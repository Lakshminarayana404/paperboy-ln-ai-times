from datetime import datetime
from zoneinfo import ZoneInfo

from paperboy import render
from paperboy.editor import Editor
from paperboy.feeds import Story, parse_feed
from paperboy.main import FIXTURES, build_pages
from paperboy.editor import OfflineEditor
from paperboy.sections import SECTIONS, feeds_for

PROFILE = {"name": "dhanashree k", "role": "Data Engineer", "tech_stack": "Python, Spark",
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
    data = {"brief": "b", "stories": [{"index": 1, "headline": "H", "summary": "s"},
                                       {"index": 1, "headline": "dup"}, {"index": 9, "headline": "fake"},
                                       {"index": "0", "headline": "bad type"}]}
    out = Editor._validate(data, stories, 3)
    assert [s["link"] for s in out["stories"]] == ["https://b"]


def test_offline_edition_renders_with_disclaimer_and_name():
    pages = build_pages(PROFILE, OfflineEditor(), offline=True)
    html = render.render(PROFILE, pages, datetime(2026, 12, 21, 8, tzinfo=ZoneInfo("America/Phoenix")))
    assert "The Dhanashree Times" in html
    assert "Data Engineer Today" in html
    assert "not legal advice" in html
    assert "<script" not in html.lower()


def test_html_is_escaped():
    pages = [{"title": "T", "brief": "<b>x</b>", "disclaimer": None,
              "stories": [{"headline": "<script>alert(1)</script>", "summary": "s", "link": "https://x", "source": "S"}]}]
    html = render.render(PROFILE, pages, datetime(2026, 12, 21))
    assert "<script>alert(1)" not in html
