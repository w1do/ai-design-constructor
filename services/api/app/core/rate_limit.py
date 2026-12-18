import asyncio
import math
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from app.core.settings import RateLimitSettings


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    retry_after_seconds: int


class RateLimitBackend(Protocol):
    async def increment(self, key: str, window_seconds: int) -> tuple[int, int]: ...


class MemoryRateLimitBackend:
    def __init__(self, clock: Callable[[], float] | None = None) -> None:
        self._clock = clock or time.monotonic
        self._entries: dict[str, tuple[float, int]] = {}
        self._lock = asyncio.Lock()

    async def increment(self, key: str, window_seconds: int) -> tuple[int, int]:
        now = self._clock()
        async with self._lock:
            window_start, count = self._entries.get(key, (now, 0))
            if now - window_start >= window_seconds:
                window_start, count = now, 0
            count += 1
            self._entries[key] = (window_start, count)
            retry_after = max(1, math.ceil(window_seconds - (now - window_start)))
            if len(self._entries) > 10000:
                self._entries = {
                    entry_key: entry
                    for entry_key, entry in self._entries.items()
                    if now - entry[0] < window_seconds
                }
            return count, retry_after


class RateLimiter:
    def __init__(self, backend: RateLimitBackend, settings: RateLimitSettings) -> None:
        self._backend = backend
        self._settings = settings

    async def check(
        self,
        key: str,
        *,
        limit: int | None = None,
        window_seconds: int | None = None,
    ) -> RateLimitResult:
        effective_limit = limit if limit is not None else self._settings.api_per_minute
        effective_window = (
            window_seconds if window_seconds is not None else self._settings.window_seconds
        )
        if not self._settings.enabled:
            return RateLimitResult(
                allowed=True,
                limit=effective_limit,
                remaining=effective_limit,
                retry_after_seconds=0,
            )
        count, retry_after = await self._backend.increment(key, effective_window)
        remaining = max(0, effective_limit - count)
        return RateLimitResult(
            allowed=count <= effective_limit,
            limit=effective_limit,
            remaining=remaining,
            retry_after_seconds=retry_after,
        )
