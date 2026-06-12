from __future__ import annotations

import pytest

from database.connection import _vector_literal


def test_vector_literal_formats_384_dimension_vectors() -> None:
    vector = _vector_literal([0.125] * 384)

    assert vector.startswith("[")
    assert vector.endswith("]")
    assert vector.count(",") == 383


def test_vector_literal_rejects_wrong_dimension() -> None:
    with pytest.raises(ValueError):
        _vector_literal([0.1, 0.2])
