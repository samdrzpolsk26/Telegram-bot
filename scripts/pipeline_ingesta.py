from __future__ import annotations

import logging
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from config.settings import get_settings
from database.connection import PostgresRepository
from utils.ai_handler import AIHandler
from utils.rss_parser import RSSItem, parse_all_feeds
from utils.security import redact_secrets
from utils.telegram_client import TelegramClient

logger = logging.getLogger(__name__)


def process_item(
    item: RSSItem,
    *,
    repo: PostgresRepository,
    ai: AIHandler,
    telegram: TelegramClient,
) -> str:
    if repo.news_exists(item.url):
        logger.info("Skipping duplicate URL before LLM call: %s", item.url)
        return "duplicate"

    generated = ai.summarize_news(item)
    if generated is None:
        logger.info("Discarded item without clear AI model/tool: %s", item.title)
        return "discarded"

    embedding = ai.embed_text(f"{item.title}\n{generated.text}")
    repo.insert_news(
        url=item.url,
        title=item.title,
        model_name=generated.model_name,
        category=generated.category,
        post=generated.text,
        embedding=embedding,
    )
    telegram.send_message(generated.text)
    logger.info("Inserted and sent news item: %s", item.title)
    return "sent"


def main() -> None:
    settings = get_settings()
    settings.configure_logging()
    settings.validate_for_ingestion()

    repo = PostgresRepository(settings)
    ai = AIHandler(settings)
    telegram = TelegramClient(settings)

    counters = {"sent": 0, "duplicate": 0, "discarded": 0, "failed": 0}
    items = parse_all_feeds(settings=settings)
    logger.info("Parsed %s candidate RSS items.", len(items))

    for item in items:
        try:
            status = process_item(item, repo=repo, ai=ai, telegram=telegram)
            counters[status] += 1
        except Exception as exc:
            counters["failed"] += 1
            logger.error(
                "Failed processing item %s: %s",
                redact_secrets(item.url),
                redact_secrets(
                    exc,
                    (
                        settings.database_url,
                        settings.groq_api_key,
                        settings.hf_api_key,
                        settings.telegram_bot_token,
                    ),
                ),
            )

    logger.info("Ingestion finished: %s", counters)


if __name__ == "__main__":
    main()
