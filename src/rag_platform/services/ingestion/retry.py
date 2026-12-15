"""Retry delay: exponential backoff with full jitter (design: start 1 s, cap 5 min)."""

from __future__ import annotations

from collections.abc import Callable


def backoff_delay(attempt: int, *, base_s: float, cap_s: float, rng: Callable[[], float]) -> float:
    """Delay before retry number `attempt` (1-based): uniform in [0, min(cap, base * 2^(n-1))]."""
    ceiling = float(min(cap_s, base_s * (2 ** max(0, attempt - 1))))
    return rng() * ceiling
