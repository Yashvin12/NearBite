from typing import Protocol


class OtpDeliveryPort(Protocol):
    """Boundary port for delivering OTP verification codes (SMS/WhatsApp/local dev)."""

    def deliver(self, *, identifier: str, code: str, purpose: str) -> None:
        ...


class CachePort(Protocol):
    """Boundary port for caching hot queries (Redis in prod, in-memory locally)."""

    def get(self, key: str) -> str | None:
        ...

    def set(self, key: str, value: str, ttl_seconds: int = 60) -> None:
        ...

    def delete(self, key: str) -> None:
        ...
