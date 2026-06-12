from __future__ import annotations

import pytest

from utils.ai_handler import _coerce_embedding, _extract_line_value, _normalize_category


def test_coerce_embedding_accepts_flat_vector() -> None:
    assert _coerce_embedding([1, 2.5, 3]) == [1.0, 2.5, 3.0]


def test_coerce_embedding_mean_pools_token_matrix() -> None:
    payload = [[1, 2, 3], [3, 4, 5]]

    assert _coerce_embedding(payload) == [2.0, 3.0, 4.0]


def test_coerce_embedding_mean_pools_batched_token_matrix() -> None:
    payload = [[[1, 2], [5, 6], [9, 10]]]

    assert _coerce_embedding(payload) == [5.0, 6.0]


def test_coerce_embedding_rejects_invalid_payload() -> None:
    with pytest.raises(ValueError):
        _coerce_embedding({"embedding": [1, 2, 3]})


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Programacion", "Programacion"),
        ("Programación", "Programacion"),
        ("Generación de Imágenes", "Generacion de Imagenes"),
        (" automatización ", "Automatizacion"),
        ("Marketing", ""),
    ],
)
def test_normalize_category_handles_accents_and_rejects_unknown(
    raw: str,
    expected: str,
) -> None:
    assert _normalize_category(raw) == expected


@pytest.mark.parametrize(
    ("text", "label", "expected"),
    [
        ("Modelo: GPT-5\nUtilidad: Programacion", "Modelo", "GPT-5"),
        ("utilidad : Audio", "Utilidad", "Audio"),
        ("- Modelo: Claude Code  \n", "Modelo", "Claude Code"),
    ],
)
def test_extract_line_value_accepts_format_variants(
    text: str,
    label: str,
    expected: str,
) -> None:
    assert _extract_line_value(text, label) == expected


def test_extract_line_value_returns_empty_string_when_missing() -> None:
    assert _extract_line_value("Resumen: Sin modelo claro", "Modelo") == ""
