import asyncio
import time
from typing import Dict, Optional

class RateLimitError(Exception):
    """Raised when rate limit is exceeded."""
    pass

class RateLimiter:
    def __init__(self, rpm: int = 60):
        self.rpm = rpm
        self.tokens = rpm
        self.last_update = time.time()
        self.lock = asyncio.Lock()
        self._retry_after: Optional[float] = None

    async def acquire(self) -> None:
        async with self.lock:
            await self._refill()
            if self._retry_after and time.time() < self._retry_after:
                raise RateLimitError(f"Rate limit in effect for {self._retry_after - time.time():.1f}s")
            if self.tokens <= 0:
                raise RateLimitError("Rate limit exceeded")
            self.tokens -= 1

    def update_retry_after(self, seconds: float) -> None:
        """Update retry-after time based on provider response."""
        self._retry_after = time.time() + seconds

    async def _refill(self) -> None:
        now = time.time()
        elapsed = now - self.last_update
        self.tokens = min(self.rpm, self.tokens + int(elapsed * (self.rpm / 60)))
        self.last_update = now