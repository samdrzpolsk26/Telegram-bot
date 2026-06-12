from __future__ import annotations

from pathlib import Path

from utils.rss_parser import clean_html, parse_feed


def test_clean_html_removes_tags_entities_and_extra_spaces() -> None:
    raw = "<p>IA &amp; datos&nbsp; con   espacios</p>"

    assert clean_html(raw) == "IA & datos con espacios"


def test_parse_feed_reads_realistic_fixture() -> None:
    fixture = Path(__file__).parent / "fixtures" / "sample_feed.xml"

    items = parse_feed(str(fixture), max_items=10, allow_local_files=True)

    assert len(items) == 2
    assert items[0].source == "AI Test Feed"
    assert items[0].title == "OpenAI presenta una nueva herramienta para programadores"
    assert items[0].url == "https://example.com/openai-tool"
    assert items[0].summary == "La herramienta ayuda a escribir, revisar y documentar codigo."
    assert items[0].published == "Fri, 12 Jun 2026 09:00:00 GMT"


def test_parse_feed_honors_max_items() -> None:
    fixture = Path(__file__).parent / "fixtures" / "sample_feed.xml"

    items = parse_feed(str(fixture), max_items=1, allow_local_files=True)

    assert len(items) == 1
