import logging
import time
from typing import Any

logger = logging.getLogger("nearbite.adapters")


class LocalOtpDeliveryAdapter:
    """Development/test OTP delivery adapter storing the last sent code in memory."""

    def __init__(self) -> None:
        self.sent_messages: list[dict[str, str]] = []

    def deliver(self, *, identifier: str, code: str, purpose: str) -> None:
        self.sent_messages.append({"identifier": identifier, "code": code, "purpose": purpose})
        logger.info("OTP dispatched via local adapter (purpose=%s)", purpose)


class InMemoryCacheAdapter:
    """Deterministic TTL cache adapter for local dev and automated tests."""

    def __init__(self) -> None:
        self._store: dict[str, tuple[float | None, str]] = {}

    def get(self, key: str) -> str | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if expires_at is not None and time.monotonic() >= expires_at:
            self._store.pop(key, None)
            return None
        return value

    def set(self, key: str, value: str, ttl_seconds: int = 60) -> None:
        expires_at = time.monotonic() + ttl_seconds if ttl_seconds > 0 else None
        self._store[key] = (expires_at, value)

    def delete(self, key: str) -> None:
        self._store.pop(key, None)


class RedisCacheAdapter:
    """Redis-backed CachePort adapter used when REDIS_URL is configured."""

    def __init__(self, redis_client: Any) -> None:
        self._client = redis_client

    def get(self, key: str) -> str | None:
        raw = self._client.get(key)
        if raw is None:
            return None
        return raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)

    def set(self, key: str, value: str, ttl_seconds: int = 60) -> None:
        self._client.set(key, value, ex=ttl_seconds)

    def delete(self, key: str) -> None:
        self._client.delete(key)


def build_cache_adapter(redis_url: str | None) -> InMemoryCacheAdapter | RedisCacheAdapter:
    if not redis_url:
        return InMemoryCacheAdapter()
    import redis

    client = redis.Redis.from_url(redis_url, socket_connect_timeout=2, socket_timeout=2)
    return RedisCacheAdapter(client)
