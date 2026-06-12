from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Iterable

from dotenv import load_dotenv


DEFAULT_RSS_FEEDS = [
    "https://huggingface.co/blog/feed.xml",
    "https://www.technologyreview.com/feed/",
    "https://venturebeat.com/category/ai/feed/",
    "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
]


def _split_csv(value: str | None, fallback: Iterable[str]) -> list[str]:
    if not value:
        return list(fallback)
    return [item.strip() for item in value.split(",") if item.strip()]


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    return int(raw)


@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str = ""
    telegram_group_id: str = ""
    database_url: str = ""
    database_sslmode: str = "require"
    groq_api_key: str = ""
    hf_api_key: str = ""
    rss_feeds: list[str] = field(default_factory=lambda: list(DEFAULT_RSS_FEEDS))
    groq_model: str = "llama3-70b-8192"
    hf_embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    ingestion_max_items_per_feed: int = 5
    semantic_match_count: int = 5
    request_timeout_seconds: int = 30
    retry_count: int = 3
    retry_sleep_seconds: int = 30
    log_level: str = "INFO"
    max_telegram_message_length: int = 3900
    max_user_input_chars: int = 1200
    max_feed_text_chars: int = 6000
    max_feed_bytes: int = 1_000_000
    max_embedding_input_chars: int = 6000
    rate_limit_messages: int = 5
    rate_limit_window_seconds: int = 60

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        return cls(
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
            telegram_group_id=os.getenv("TELEGRAM_GROUP_ID", ""),
            database_url=os.getenv("DATABASE_URL", ""),
            database_sslmode=os.getenv("DATABASE_SSLMODE") or "require",
            groq_api_key=os.getenv("GROQ_API_KEY", ""),
            hf_api_key=os.getenv("HF_API_KEY", ""),
            rss_feeds=_split_csv(os.getenv("RSS_FEEDS"), DEFAULT_RSS_FEEDS),
            groq_model=os.getenv("GROQ_MODEL") or "llama3-70b-8192",
            hf_embedding_model=(
                os.getenv("HF_EMBEDDING_MODEL")
                or "sentence-transformers/all-MiniLM-L6-v2"
            ),
            ingestion_max_items_per_feed=_int_env("INGESTION_MAX_ITEMS_PER_FEED", 5),
            semantic_match_count=_int_env("SEMANTIC_MATCH_COUNT", 5),
            request_timeout_seconds=_int_env("REQUEST_TIMEOUT_SECONDS", 30),
            retry_count=_int_env("RETRY_COUNT", 3),
            retry_sleep_seconds=_int_env("RETRY_SLEEP_SECONDS", 30),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
            max_user_input_chars=_int_env("MAX_USER_INPUT_CHARS", 1200),
            max_feed_text_chars=_int_env("MAX_FEED_TEXT_CHARS", 6000),
            max_feed_bytes=_int_env("MAX_FEED_BYTES", 1_000_000),
            max_embedding_input_chars=_int_env("MAX_EMBEDDING_INPUT_CHARS", 6000),
            rate_limit_messages=_int_env("RATE_LIMIT_MESSAGES", 5),
            rate_limit_window_seconds=_int_env("RATE_LIMIT_WINDOW_SECONDS", 60),
        )

    def configure_logging(self) -> None:
        logging.basicConfig(
            level=getattr(logging, self.log_level.upper(), logging.INFO),
            format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        )

    def validate_for_ingestion(self) -> None:
        self._require(
            "telegram_bot_token",
            "telegram_group_id",
            "database_url",
            "groq_api_key",
            "hf_api_key",
        )

    def validate_for_bot(self) -> None:
        self._require(
            "telegram_bot_token",
            "telegram_group_id",
            "database_url",
            "groq_api_key",
            "hf_api_key",
        )

    def _require(self, *field_names: str) -> None:
        missing = [name for name in field_names if not getattr(self, name)]
        if missing:
            joined = ", ".join(_field_to_env_name(name) for name in missing)
            raise RuntimeError(f"Missing required environment variables: {joined}")


def _field_to_env_name(field_name: str) -> str:
    return field_name.upper()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings.from_env()
