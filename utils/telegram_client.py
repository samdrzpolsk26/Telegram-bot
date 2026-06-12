from __future__ import annotations

import logging
import time

import requests

from config.settings import Settings, get_settings
from utils.security import redact_secrets

logger = logging.getLogger(__name__)


class TelegramClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.base_url = f"https://api.telegram.org/bot{self.settings.telegram_bot_token}"

    def send_message(self, text: str) -> None:
        payload = {
            "chat_id": self.settings.telegram_group_id,
            "text": text[: self.settings.max_telegram_message_length],
            "disable_web_page_preview": False,
        }
        self._post_with_retry("sendMessage", payload)

    def _post_with_retry(self, method: str, payload: dict) -> dict:
        url = f"{self.base_url}/{method}"
        last_error: Exception | None = None
        for attempt in range(1, self.settings.retry_count + 1):
            try:
                response = requests.post(
                    url,
                    json=payload,
                    timeout=self.settings.request_timeout_seconds,
                )
                if response.status_code == 429:
                    sleep_for = int(
                        response.headers.get(
                            "Retry-After",
                            self.settings.retry_sleep_seconds,
                        )
                    )
                    logger.warning("Telegram rate limit. Sleeping %s seconds.", sleep_for)
                    time.sleep(sleep_for)
                    continue
                response.raise_for_status()
                data = response.json()
                if not data.get("ok"):
                    raise RuntimeError(f"Telegram API error: {data}")
                return data
            except Exception as exc:
                last_error = exc
                logger.warning(
                    "Telegram request failed on attempt %s: %s",
                    attempt,
                    redact_secrets(exc, (self.settings.telegram_bot_token,)),
                )
                if attempt < self.settings.retry_count:
                    time.sleep(self.settings.retry_sleep_seconds)
        raise RuntimeError(
            f"Telegram request failed after retries: {redact_secrets(last_error)}"
        ) from None
