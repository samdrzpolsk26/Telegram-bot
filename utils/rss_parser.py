from __future__ import annotations

import logging
from dataclasses import dataclass
from html import unescape
from typing import Iterable
from urllib.parse import urljoin

import feedparser
import requests
from bs4 import BeautifulSoup

from config.settings import Settings, get_settings
from utils.security import (
    SecurityValidationError,
    assert_safe_public_url,
    contains_prompt_injection,
    sanitize_feed_text,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RSSItem:
    title: str
    url: str
    summary: str
    published: str
    source: str

    def to_prompt_text(self) -> str:
        return (
            f"Fuente: {self.source}\n"
            f"Titulo: {self.title}\n"
            f"URL: {self.url}\n"
            f"Fecha: {self.published or 'sin fecha'}\n"
            f"Extracto: {self.summary}"
        )


def clean_html(value: str | None) -> str:
    if not value:
        return ""
    text = BeautifulSoup(value, "html.parser").get_text(" ", strip=True)
    return " ".join(unescape(text).split())


def parse_feed(
    feed_url: str,
    max_items: int,
    *,
    settings: Settings | None = None,
    allow_local_files: bool = False,
) -> list[RSSItem]:
    settings = settings or get_settings()
    if not allow_local_files:
        assert_safe_public_url(feed_url)

    logger.info("Reading RSS feed: %s", feed_url)
    parsed = feedparser.parse(
        feed_url if allow_local_files else _fetch_feed_bytes(feed_url, settings)
    )
    if parsed.bozo:
        logger.warning("Feed parser warning for %s: %s", feed_url, parsed.bozo_exception)

    source = sanitize_feed_text(
        clean_html(parsed.feed.get("title", feed_url)),
        120,
    )
    items: list[RSSItem] = []
    for entry in parsed.entries[:max_items]:
        url = entry.get("link", "").strip()
        if not allow_local_files:
            try:
                assert_safe_public_url(url)
            except SecurityValidationError:
                logger.warning("Skipping RSS item with unsafe URL: %s", url)
                continue

        title = sanitize_feed_text(clean_html(entry.get("title", "")), 256)
        if not url or not title:
            continue

        summary = sanitize_feed_text(
            clean_html(
                entry.get("summary")
                or entry.get("description")
                or entry.get("content", [{}])[0].get("value", "")
            ),
            settings.max_feed_text_chars,
        )
        if contains_prompt_injection(f"{title} {summary}"):
            logger.warning("RSS item contains prompt-injection markers: %s", url)

        published = entry.get("published") or entry.get("updated") or ""
        items.append(
            RSSItem(
                title=title,
                url=url,
                summary=summary,
                published=published,
                source=source,
            )
        )
    return items


def parse_all_feeds(
    feeds: Iterable[str] | None = None,
    settings: Settings | None = None,
) -> list[RSSItem]:
    settings = settings or get_settings()
    feed_urls = list(feeds or settings.rss_feeds)
    max_items = settings.ingestion_max_items_per_feed

    seen: set[str] = set()
    all_items: list[RSSItem] = []
    for feed_url in feed_urls:
        try:
            for item in parse_feed(feed_url, max_items=max_items, settings=settings):
                if item.url in seen:
                    continue
                seen.add(item.url)
                all_items.append(item)
        except Exception:
            logger.exception("Could not parse feed: %s", feed_url)
    return all_items


def _fetch_feed_bytes(feed_url: str, settings: Settings) -> bytes:
    response = _get_feed(feed_url, settings)
    if response.is_redirect:
        location = response.headers.get("Location", "")
        redirect_url = urljoin(feed_url, location)
        assert_safe_public_url(redirect_url)
        response = _get_feed(redirect_url, settings)

    response.raise_for_status()
    chunks: list[bytes] = []
    total = 0
    for chunk in response.iter_content(chunk_size=65_536):
        if not chunk:
            continue
        total += len(chunk)
        if total > settings.max_feed_bytes:
            raise SecurityValidationError("RSS feed exceeded maximum allowed size.")
        chunks.append(chunk)
    return b"".join(chunks)


def _get_feed(feed_url: str, settings: Settings) -> requests.Response:
    return requests.get(
        feed_url,
        allow_redirects=False,
        headers={"User-Agent": "telegram-ai-curation-bot/1.0"},
        stream=True,
        timeout=settings.request_timeout_seconds,
    )
