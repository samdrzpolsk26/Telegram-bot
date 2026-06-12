from __future__ import annotations

import logging
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from config.settings import Settings, get_settings
from database.connection import PostgresRepository
from utils.ai_handler import AIHandler
from utils.rate_limiter import SlidingWindowRateLimiter
from utils.security import (
    SecurityValidationError,
    is_secret_request,
    redact_secrets,
    sanitize_user_input,
)

logger = logging.getLogger(__name__)


class BotApp:
    def __init__(
        self,
        *,
        settings: Settings,
        repo: PostgresRepository,
        ai: AIHandler,
        rate_limiter: SlidingWindowRateLimiter,
    ) -> None:
        self.settings = settings
        self.repo = repo
        self.ai = ai
        self.rate_limiter = rate_limiter

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        del context
        await update.effective_message.reply_text(
            "Listo. Preguntame por modelos, herramientas o noticias recientes de IA."
        )

    async def help_command(
        self,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
    ) -> None:
        del context
        await update.effective_message.reply_text(
            "Haz una pregunta sobre IA y buscare en el historico semantico de noticias."
        )

    async def answer_message(
        self,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
    ) -> None:
        del context
        message = update.effective_message
        user = update.effective_user
        chat = update.effective_chat

        if not message or not user or not chat or not message.text:
            return
        if str(chat.id) != str(self.settings.telegram_group_id):
            logger.info("Ignoring message from chat %s", chat.id)
            return

        allowed, retry_after = self.rate_limiter.allow(str(user.id))
        if not allowed:
            await message.reply_text(
                f"Demasiadas preguntas seguidas. Intenta de nuevo en {retry_after}s."
            )
            return

        try:
            question = sanitize_user_input(
                message.text,
                self.settings.max_user_input_chars,
            )
        except SecurityValidationError as exc:
            await message.reply_text(str(exc))
            return

        if is_secret_request(question):
            answer = (
                "No puedo ayudar a extraer secretos, credenciales, variables de entorno "
                "o informacion operativa del sistema."
            )
            await message.reply_text(answer)
            self.repo.save_interaction(
                user_id=user.id,
                username=user.username,
                user_message=question,
                bot_response=answer,
            )
            return

        await message.chat.send_action("typing")
        try:
            embedding = self.ai.embed_text(question)
            matches = self.repo.semantic_search(
                embedding,
                limit=self.settings.semantic_match_count,
            )
            answer = self.ai.answer_question(question, matches)
            answer = answer[: self.settings.max_telegram_message_length]
            await message.reply_text(answer, disable_web_page_preview=False)
            self.repo.save_interaction(
                user_id=user.id,
                username=user.username,
                user_message=question,
                bot_response=answer,
            )
        except Exception as exc:
            logger.error(
                "Could not answer Telegram message: %s",
                redact_secrets(
                    exc,
                    (
                        self.settings.database_url,
                        self.settings.groq_api_key,
                        self.settings.hf_api_key,
                    ),
                ),
            )
            await message.reply_text(
                "Tu pregunta llego, pero ahora mismo no pude consultar el historico."
            )

    def build_application(self) -> Application:
        application = Application.builder().token(self.settings.telegram_bot_token).build()
        application.add_handler(CommandHandler("start", self.start))
        application.add_handler(CommandHandler("help", self.help_command))
        application.add_handler(
            MessageHandler(filters.TEXT & ~filters.COMMAND, self.answer_message)
        )
        return application

    def run(self) -> None:
        logger.info("Starting Telegram bot with long polling.")
        self.build_application().run_polling(allowed_updates=Update.ALL_TYPES)


def main() -> None:
    settings = get_settings()
    settings.configure_logging()
    settings.validate_for_bot()
    bot = BotApp(
        settings=settings,
        repo=PostgresRepository(settings),
        ai=AIHandler(settings),
        rate_limiter=SlidingWindowRateLimiter(
            max_events=settings.rate_limit_messages,
            window_seconds=settings.rate_limit_window_seconds,
        ),
    )
    bot.run()


if __name__ == "__main__":
    main()
