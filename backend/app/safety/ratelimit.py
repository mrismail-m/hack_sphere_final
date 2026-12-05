"""In-process token buckets keyed by pseudonymous customer ID."""

from collections.abc import Callable
from dataclasses import dataclass
from time import monotonic


@dataclass
class _Bucket:
    tokens: float
    instant: float


class RateLimiter:
    def __init__(
        self, capacity: int, refill_seconds: float, clock: Callable[[], float] = monotonic
    ) -> None:
        if capacity < 1 or refill_seconds <= 0:
            raise ValueError("Rate limit capacity and period must be positive")
        self.capacity = capacity
        self.refill_rate = capacity / refill_seconds
        self.refill_seconds = refill_seconds
        self.clock = clock
        self.buckets: dict[str, _Bucket] = {}
        self.next_cleanup = 0.0

    def allow(self, customer_pid: str) -> bool:
        now = self.clock()
        if now >= self.next_cleanup:
            self.buckets = {
                pid: bucket for pid, bucket in self.buckets.items()
                if now - bucket.instant < self.refill_seconds
            }
            self.next_cleanup = now + self.refill_seconds
        bucket = self.buckets.setdefault(customer_pid, _Bucket(self.capacity, now))
        bucket.tokens = min(self.capacity, bucket.tokens + (now - bucket.instant) * self.refill_rate)
        bucket.instant = now
        if bucket.tokens < 1:
            return False
        bucket.tokens -= 1
        return True
