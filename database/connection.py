from __future__ import annotations

from typing import Any

import psycopg
from psycopg.rows import dict_row

from config.settings import Settings, get_settings


class PostgresRepository:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def _connect(self) -> psycopg.Connection:
        return psycopg.connect(
            self.settings.database_url,
            autocommit=True,
            connect_timeout=10,
            row_factory=dict_row,
            sslmode=self.settings.database_sslmode,
        )

    def news_exists(self, url: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                """
                select exists(
                    select 1
                    from public.noticias
                    where url_origen = %s
                ) as exists
                """,
                (url,),
            ).fetchone()
        return bool(row and row["exists"])

    def insert_news(
        self,
        *,
        url: str,
        title: str,
        model_name: str | None,
        category: str | None,
        post: str,
        embedding: list[float],
    ) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                """
                insert into public.noticias (
                    url_origen,
                    titulo_original,
                    modelo_ia,
                    categoria_fija,
                    post_generado,
                    embedding_contenido
                )
                values (%s, %s, %s, %s, %s, %s::vector)
                returning
                    id,
                    url_origen,
                    titulo_original,
                    modelo_ia,
                    categoria_fija,
                    post_generado,
                    fecha_registro
                """,
                (
                    url[:512],
                    title[:256],
                    (model_name or "")[:100],
                    (category or "")[:50],
                    post,
                    _vector_literal(embedding),
                ),
            ).fetchone()
        if row is None:
            raise RuntimeError("PostgreSQL insert returned no data.")
        return dict(row)

    def semantic_search(self, embedding: list[float], limit: int = 5) -> list[dict[str, Any]]:
        safe_limit = max(1, min(limit, 10))
        with self._connect() as conn:
            rows = conn.execute(
                """
                select *
                from public.match_noticias(%s::vector, %s)
                """,
                (_vector_literal(embedding), safe_limit),
            ).fetchall()
        return [dict(row) for row in rows]

    def save_interaction(
        self,
        *,
        user_id: int,
        username: str | None,
        user_message: str,
        bot_response: str,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                insert into public.interacciones_usuarios (
                    usuario_id,
                    username,
                    mensaje_usuario,
                    respuesta_bot
                )
                values (%s, %s, %s, %s)
                """,
                (
                    user_id,
                    (username or "")[:100],
                    user_message,
                    bot_response,
                ),
            )

    def fetch_recent_news(self, limit: int = 5) -> list[dict[str, Any]]:
        safe_limit = max(1, min(limit, 10))
        with self._connect() as conn:
            rows = conn.execute(
                """
                select
                    id,
                    url_origen,
                    titulo_original,
                    modelo_ia,
                    categoria_fija,
                    post_generado,
                    fecha_registro
                from public.noticias
                order by fecha_registro desc
                limit %s
                """,
                (safe_limit,),
            ).fetchall()
        return [dict(row) for row in rows]


def _vector_literal(embedding: list[float]) -> str:
    if len(embedding) != 384:
        raise ValueError(f"Expected a 384-dimensional vector, got {len(embedding)}.")
    return "[" + ",".join(f"{float(value):.8g}" for value in embedding) + "]"
