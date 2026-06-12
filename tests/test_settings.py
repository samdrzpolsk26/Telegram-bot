from __future__ import annotations

import pytest

from config.settings import Settings


def test_validate_for_bot_uses_settings_fields_not_environment(monkeypatch) -> None:
    for name in (
        "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_GROUP_ID",
        "DATABASE_URL",
        "GROQ_API_KEY",
        "HF_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)

    settings = Settings(
        telegram_bot_token="telegram",
        telegram_group_id="-100123",
        database_url="postgresql://bot_runtime:secret@example.com:5432/app",
        groq_api_key="groq",
        hf_api_key="hf",
    )

    settings.validate_for_bot()


def test_validate_for_ingestion_reports_missing_env_names() -> None:
    settings = Settings(telegram_bot_token="telegram")

    with pytest.raises(RuntimeError) as exc_info:
        settings.validate_for_ingestion()

    message = str(exc_info.value)
    assert "TELEGRAM_GROUP_ID" in message
    assert "DATABASE_URL" in message
    assert "TELEGRAM_BOT_TOKEN" not in message
