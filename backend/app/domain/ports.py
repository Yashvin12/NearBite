from dataclasses import dataclass, field
from typing import Any, Protocol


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


@dataclass(frozen=True)
class ExtractedIntent:
    """Structured result returned by an LLMIntentExtractor implementation."""

    detected_action: str
    is_mutation: bool
    language: str
    payload: dict[str, Any] = field(default_factory=dict)
    uncertainty_flags: list[str] = field(default_factory=list)
    confidence: float = 1.0


@dataclass(frozen=True)
class TranscriptionResult:
    """Structured result returned by a SpeechToTextPort implementation."""

    text: str
    language: str
    confidence: float
    provider: str
    uncertainty_flags: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class OCRResult:
    """Structured result returned by a MenuOCRPort implementation."""

    text: str
    lines: list[str]
    language: str
    confidence: float
    provider: str
    uncertainty_flags: list[str] = field(default_factory=list)


class LLMIntentExtractor(Protocol):
    """Boundary port for parsing multilingual Mess Owner AI Commands (ADR-0004)."""

    def extract_intent(
        self,
        *,
        command_text: str,
        source_type: str,
        context: dict[str, Any],
    ) -> ExtractedIntent:
        ...


class SpeechToTextPort(Protocol):
    """Boundary port for transcribing owner voice commands (Whisper/local fallback)."""

    def transcribe(
        self,
        *,
        audio_bytes: bytes,
        filename: str,
        content_type: str | None = None,
    ) -> TranscriptionResult:
        ...


class MenuOCRPort(Protocol):
    """Boundary port for extracting menu text from images or PDFs (PaddleOCR/local)."""

    def extract_menu_text(
        self,
        *,
        file_bytes: bytes,
        filename: str,
        content_type: str | None = None,
    ) -> OCRResult:
        ...
