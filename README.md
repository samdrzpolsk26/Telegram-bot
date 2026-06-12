# Telegram AI Curation Bot

Bot de Telegram para curar noticias de IA desde RSS, publicar resumenes en un
grupo y responder preguntas usando busqueda semantica sobre PostgreSQL + pgvector.

## Stack

- Python 3.11+
- PostgreSQL con extension `vector`
- Groq para resumenes y respuestas
- Hugging Face Inference API para embeddings
- Telegram Bot API
- systemd para proceso continuo y timer de ingesta

## Estructura

- `scripts/pipeline_ingesta.py`: ingesta RSS, deduplicacion, resumen y publicacion.
- `scripts/bot_listener.py`: listener de Telegram con rate limit por usuario.
- `database/connection.py`: acceso PostgreSQL con queries parametrizadas.
- `utils/ai_handler.py`: frontera LLM, prompts y llamadas HTTP.
- `utils/rss_parser.py`: descarga y normalizacion segura de feeds.
- `utils/security.py`: sanitizacion, redaccion de secretos y validacion SSRF.
- `sql/schema.sql`: tablas, funcion vectorial, roles y RLS.
- `deploy/systemd/`: unidades para servidor privado.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.lock
```

En Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.lock
```

Configura variables desde `.env.example` y ejecuta `sql/schema.sql` con un usuario
administrador de PostgreSQL. El bot debe conectar con el rol `bot_runtime`, nunca con
superuser.

## Ejecucion local

```bash
python scripts/pipeline_ingesta.py
python scripts/bot_listener.py
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

La suite cubre parsing RSS, normalizacion de embeddings, extraccion de campos,
validacion de settings, rate limiting y controles de seguridad puros.

## Variables

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_GROUP_ID`
- `DATABASE_URL`
- `DATABASE_SSLMODE`
- `GROQ_API_KEY`
- `HF_API_KEY`

Opcionales:

- `RSS_FEEDS`
- `GROQ_MODEL`
- `HF_EMBEDDING_MODEL`
- `INGESTION_MAX_ITEMS_PER_FEED`
- `SEMANTIC_MATCH_COUNT`
- `MAX_USER_INPUT_CHARS`
- `MAX_FEED_TEXT_CHARS`
- `MAX_FEED_BYTES`
- `MAX_EMBEDDING_INPUT_CHARS`
- `RATE_LIMIT_MESSAGES`
- `RATE_LIMIT_WINDOW_SECONDS`

## Servidor privado

Usa los archivos de `deploy/systemd/`. La configuracion esperada es:

```bash
/opt/telegram-ai-bot
/etc/telegram-ai-bot/bot.env
```

Mantener `/etc/telegram-ai-bot/bot.env` fuera del repo, con permisos `640`, owner
`root` y grupo `telegrambot`.

## Seguridad

- PostgreSQL directo con rol de runtime y RLS forzada.
- Sin permisos publicos sobre tablas ni funciones.
- `interacciones_usuarios` solo permite `INSERT` al bot, no `SELECT`.
- Feeds RSS validados contra SSRF, redirects y tamano maximo.
- Entradas de usuario limitadas antes de llamar APIs externas.
- Contexto de usuario/RSS enviado al LLM como dato no confiable.
- Bloqueo de solicitudes orientadas a extraer secretos o datos operativos.
- Rate limiting en memoria por usuario de Telegram.
- Redaccion de secretos en errores de red y logs.
