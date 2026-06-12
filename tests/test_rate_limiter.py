from __future__ import annotations

from utils.rate_limiter import SlidingWindowRateLimiter


def test_rate_limiter_blocks_after_window_capacity() -> None:
    limiter = SlidingWindowRateLimiter(max_events=2, window_seconds=60)

    assert limiter.allow("user-1") == (True, 0)
    assert limiter.allow("user-1") == (True, 0)

    allowed, retry_after = limiter.allow("user-1")

    assert allowed is False
    assert retry_after > 0


def test_rate_limiter_isolated_by_key() -> None:
    limiter = SlidingWindowRateLimiter(max_events=1, window_seconds=60)

    assert limiter.allow("user-1") == (True, 0)
    assert limiter.allow("user-2") == (True, 0)
