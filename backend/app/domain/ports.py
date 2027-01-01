from dataclasses import dataclass, field
from typing import Any, Literal, Protocol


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


@dataclass(frozen=True)
class ChatbotActorContext:
    """Verified actor identity derived strictly from the request JWT."""

    user_id: int | None = None
    role: str | None = None


@dataclass(frozen=True)
class ChatbotLocationContext:
    """Optional location context forwarded to the chatbot backend."""

    locality: str | None = None
    lat: float | None = None
    lng: float | None = None


@dataclass(frozen=True)
class ChatbotMessageRequest:
    """Normalized request passed across the ChatbotPort boundary."""

    message: str
    session_id: str
    actor: ChatbotActorContext = field(default_factory=ChatbotActorContext)
    location: ChatbotLocationContext | None = None


@dataclass(frozen=True)
class ChatbotCouponBadge:
    """Compact coupon badge returned inside suggested Mess cards."""

    code: str
    title: str | None = None
    discount_type: str | None = None
    discount_value: float | None = None


@dataclass(frozen=True)
class ChatbotSuggestedMess:
    """Normalized Mess/Thali recommendation card returned by ChatbotPort."""

    name: str
    id: int | None = None
    slug: str | None = None
    effective_price: float | None = None
    original_price: float | None = None
    applied_coupon: ChatbotCouponBadge | None = None
    distance_km: float | None = None
    is_open: bool | None = None
    locality: str | None = None
    rating: float | None = None
    dietary: str | None = None
    monthly_price: float | None = None
    address: str | None = None
    contact: str | None = None
    opening_time: str | None = None
    closing_time: str | None = None
    signature_thali_name: str | None = None
    verified_item_count: int | None = None


@dataclass(frozen=True)
class ChatbotReply:
    """Structured result returned by a ChatbotPort implementation."""

    session_id: str
    reply: str
    suggested_messes: list[ChatbotSuggestedMess] = field(default_factory=list)
    quick_replies: list[str] = field(default_factory=list)
    source: Literal["n8n", "local_fallback"] = "local_fallback"
    response_type: str | None = None
    is_mock_data: bool = False
    proposal: dict[str, Any] | None = None


class ChatbotPort(Protocol):
    """Boundary port for the NearBite conversational chatbot (n8n/local fallback)."""

    def send_message(self, request: ChatbotMessageRequest) -> ChatbotReply:
        ...
