"""Small process-local controls suitable for the single-process learning MVP."""

import asyncio
import time
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable
from typing import TypeVar

T = TypeVar("T")


class TTLCache:
    def __init__(self):
        self._items: dict[str, tuple[float, object]] = {}

    def get(self, key: str):
        item = self._items.get(key)
        if item is None:
            return None
        expires_at, value = item
        if expires_at <= time.monotonic():
            self._items.pop(key, None)
            return None
        return value

    def set(self, key: str, value: object, ttl_seconds: int) -> None:
        self._items[key] = (time.monotonic() + max(0, ttl_seconds), value)


async def retry_async(operation: Callable[[], Awaitable[T]], *, attempts: int, retryable: tuple[type[Exception], ...], base_delay: float = 0.2) -> T:
    for attempt in range(max(1, attempts)):
        try:
            return await operation()
        except retryable:
            if attempt + 1 >= max(1, attempts):
                raise
            await asyncio.sleep(base_delay * (2**attempt))
    raise RuntimeError("retry loop exited unexpectedly")


class SlidingWindowRateLimiter:
    """In-memory per-client limiter; use a shared backend for multi-worker deployments."""

    def __init__(self):
        self._events: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, *, limit: int, window_seconds: int) -> bool:
        now = time.monotonic()
        events = self._events[key]
        cutoff = now - window_seconds
        while events and events[0] <= cutoff:
            events.popleft()
        if len(events) >= limit:
            return False
        events.append(now)
        return True


financial_cache = TTLCache()
rate_limiter = SlidingWindowRateLimiter()
