"""Chatbot integration domain module (ADR-0003, ADR-0004).

Provides:
- ``N8nWebhookChatbotAdapter``: HTTP adapter for the n8n chatbot webhook that
  accepts both the current Postman contract (``message``, ``sessionid``,
  ``type``, ``results[]``, ``is_mock_data``) and the enriched live-DB contract
  (``reply``, ``session_id``, ``suggested_messes[]``, ``quick_replies[]``).
- ``LocalFallbackChatbotAdapter``: Deterministic offline adapter backed by real
  database queries via ``ChatbotToolService`` (``DiscoveryEngine`` +
  ``PricingEngine``) — never hardcoded mock listings.
- ``ChatbotService``: Deep domain orchestrator that delegates Mess Owner AI
  commands to ``OwnerAIAssistant`` (so mutations always become
  ``PendingChangeProposal`` rows with ``AuditLog`` entries on approval) and
  routes conversational discovery/Q&A strictly through ``ChatbotPort``.
"""

from __future__ import annotations

from decimal import Decimal
import logging
import math
import re
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import DietaryPreference, Mess, User, UserRole
from app.domain.chatbot_tools import ChatbotToolService
from app.domain.discovery import SUPPORTED_LOCALITIES, DiscoveryFilters, SortOption
from app.domain.owner import OwnerAIAssistant, _format_inr
from app.domain.ports import (
    CachePort,
    ChatbotActorContext,
    ChatbotCouponBadge,
    ChatbotLocationContext,
    ChatbotMessageRequest,
    ChatbotPort,
    ChatbotReply,
    ChatbotSuggestedMess,
    LLMIntentExtractor,
    MenuOCRPort,
    SpeechToTextPort,
)

logger = logging.getLogger("nearbite.chatbot")

DEFAULT_DISCOVERY_QUICK_REPLIES: list[str] = [
    "Veg thali under ₹90",
    "Best Effective Price nearby",
    "Open messes right now",
    "Highest rated veg mess",
]

OWNER_DEFAULT_QUICK_REPLIES: list[str] = [
    "What are my weekly sales?",
    "Which thali is most ordered?",
]

ACTIVITY_KEYWORDS: tuple[str, ...] = (
    "my order",
    "my orders",
    "active order",
    "my subscription",
    "my subscriptions",
    "my visit",
    "my visits",
    "verified visit",
    "my complaint",
    "my complaints",
)


class ChatbotError(Exception):
    """Domain error mapped cleanly to structured HTTP responses without secret leaks."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _as_optional_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    parsed: float | None = None
    if isinstance(value, (int, float)):
        parsed = float(value)
    elif isinstance(value, str):
        cleaned = value.strip().replace("₹", "").replace(",", "")
        if not cleaned:
            return None
        try:
            parsed = float(cleaned)
        except ValueError:
            return None
    if parsed is None or not math.isfinite(parsed):
        return None
    return parsed


def _as_optional_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return None


def _as_optional_bool(value: Any) -> bool | None:
    return value if isinstance(value, bool) else None


def _strict_optional_str(value: Any) -> str | None:
    """Return stripped string if str, None if None; raise 502 on any other type."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ChatbotError(502, "Chatbot service returned an invalid response")
    stripped = value.strip()
    return stripped or None


def _normalize_dietary_label(value: Any) -> str | None:
    raw = _strict_optional_str(value)
    if raw is None:
        return None
    lowered = raw.lower().replace("_", "-").strip()
    if lowered in {"vegetarian", "pure veg", "veg"}:
        return "veg"
    if lowered in {"non vegetarian", "non-vegetarian", "non veg", "non-veg", "nonveg"}:
        return "non-veg"
    if lowered == "jain":
        return "jain"
    return lowered


def _parse_coupon_badge(raw: Any) -> ChatbotCouponBadge | None:
    if raw is None:
        return None
    if isinstance(raw, str):
        code = raw.strip()
        return ChatbotCouponBadge(code=code) if code else None
    if isinstance(raw, dict):
        code = _strict_optional_str(raw.get("code"))
        if not code:
            return None
        return ChatbotCouponBadge(
            code=code,
            title=_strict_optional_str(raw.get("title")),
            discount_type=_strict_optional_str(raw.get("discount_type")),
            discount_value=_as_optional_float(raw.get("discount_value")),
        )
    return None


def _parse_suggested_mess(raw: Any) -> ChatbotSuggestedMess:
    if not isinstance(raw, dict):
        raise ChatbotError(502, "Chatbot service returned an invalid response")
    name = _strict_optional_str(raw.get("name"))
    if not name:
        raise ChatbotError(502, "Chatbot service returned an invalid response")

    mess_id = _as_optional_int(raw.get("mess_id"))
    if mess_id is None:
        mess_id = _as_optional_int(raw.get("id"))

    return ChatbotSuggestedMess(
        name=name,
        id=mess_id,
        slug=_strict_optional_str(raw.get("slug")),
        effective_price=_as_optional_float(raw.get("effective_price")),
        original_price=_as_optional_float(raw.get("original_price")),
        applied_coupon=_parse_coupon_badge(raw.get("applied_coupon")),
        distance_km=_as_optional_float(raw.get("distance_km")),
        is_open=_as_optional_bool(raw.get("is_open")),
        locality=_strict_optional_str(raw.get("locality") if "locality" in raw else raw.get("area")),
        rating=_as_optional_float(raw.get("rating")),
        dietary=_normalize_dietary_label(raw.get("dietary") if "dietary" in raw else raw.get("food_type")),
        monthly_price=_as_optional_float(raw.get("monthly_price")),
        address=_strict_optional_str(raw.get("address")),
        contact=_strict_optional_str(raw.get("contact") if "contact" in raw else raw.get("phone")),
        opening_time=_strict_optional_str(raw.get("opening_time")),
        closing_time=_strict_optional_str(raw.get("closing_time")),
        signature_thali_name=_strict_optional_str(raw.get("signature_thali_name")),
        verified_item_count=_as_optional_int(raw.get("verified_item_count")),
    )


def _extract_discovery_filters(
    message: str,
    location: ChatbotLocationContext | None,
    customer_id: int | None,
) -> DiscoveryFilters:
    lower = message.lower()

    dietary: DietaryPreference | None = None
    if "jain" in lower:
        dietary = DietaryPreference.JAIN
    elif "non-veg" in lower or "non veg" in lower or "chicken" in lower or "egg" in lower:
        dietary = DietaryPreference.NON_VEG
    elif "veg" in lower or "vegetarian" in lower:
        dietary = DietaryPreference.VEG

    max_price: Decimal | None = None
    price_match = re.search(
        r"(?:under|below|less\s+than|max|upto|up\s+to|<=?)\s*(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d{1,2})?)",
        lower,
    )
    if price_match:
        max_price = Decimal(price_match.group(1))

    locality = location.locality.strip() if location and location.locality else None
    if not locality:
        for known_locality, _lat, _lng in SUPPORTED_LOCALITIES:
            if known_locality.lower() in lower:
                locality = known_locality
                break

    sort_by = SortOption.BEST_VALUE
    if any(phrase in lower for phrase in ("highest rated", "top rated", "best rated", "rating")):
        sort_by = SortOption.HIGHEST_RATED
    elif any(phrase in lower for phrase in ("cheapest", "lowest price", "affordable")):
        sort_by = SortOption.LOWEST_FINAL_PRICE
    elif any(phrase in lower for phrase in ("nearest", "closest", "near me")):
        sort_by = SortOption.NEAREST

    open_only = any(phrase in lower for phrase in ("open now", "open right now", "currently open", "open messes"))

    return DiscoveryFilters(
        locality=locality,
        lat=location.lat if location else None,
        lng=location.lng if location else None,
        dietary=dietary,
        max_price=max_price,
        open_only=open_only,
        sort_by=sort_by,
        customer_id=customer_id,
    )


class N8nWebhookChatbotAdapter:
    """HTTP adapter for the external n8n chatbot webhook (ADR-0004)."""

    def __init__(
        self,
        *,
        webhook_url: str,
        auth_token: str | None = None,
        timeout_seconds: float = 15.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._webhook_url = webhook_url.strip()
        self._auth_token = auth_token.strip() if auth_token and auth_token.strip() else None
        self._timeout_seconds = timeout_seconds
        self._transport = transport

    def send_message(self, request: ChatbotMessageRequest) -> ChatbotReply:
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self._auth_token is not None:
            headers["Authorization"] = f"Bearer {self._auth_token}"

        payload: dict[str, Any] = {
            "message": request.message,
            # Matches the confirmed n8n webhook contract (no underscore).
            "sessionid": request.session_id,
        }
        if request.actor.user_id is not None or request.actor.role is not None:
            payload["actor"] = {
                "user_id": request.actor.user_id,
                "role": request.actor.role,
            }
        if request.location is not None:
            loc_payload: dict[str, Any] = {}
            if request.location.locality is not None:
                loc_payload["locality"] = request.location.locality
            if request.location.lat is not None:
                loc_payload["lat"] = request.location.lat
            if request.location.lng is not None:
                loc_payload["lng"] = request.location.lng
            if loc_payload:
                payload["location"] = loc_payload

        try:
            with httpx.Client(timeout=self._timeout_seconds, transport=self._transport) as client:
                response = client.post(
                    self._webhook_url,
                    headers=headers,
                    json=payload,
                )
                response.raise_for_status()
        except httpx.TimeoutException as exc:
            logger.warning("n8n chatbot webhook timed out")
            raise ChatbotError(504, "Chatbot service timed out") from exc
        except httpx.HTTPStatusError as exc:
            logger.warning("n8n chatbot webhook returned HTTP %s", exc.response.status_code)
            raise ChatbotError(502, "Chatbot upstream returned an error") from exc
        except httpx.RequestError as exc:
            logger.warning("n8n chatbot webhook request failed: %s", type(exc).__name__)
            raise ChatbotError(502, "Chatbot service is currently unreachable") from exc

        try:
            data = response.json()
        except ValueError as exc:
            raise ChatbotError(502, "Chatbot service returned an invalid response") from exc

        if not isinstance(data, dict):
            raise ChatbotError(502, "Chatbot service returned an invalid response")

        reply_text = _strict_optional_str(data.get("reply")) or _strict_optional_str(data.get("message"))
        if not reply_text:
            raise ChatbotError(502, "Chatbot service returned an invalid response")

        raw_items = data.get("suggested_messes")
        if raw_items is None:
            raw_items = data.get("results")
        suggested_messes: list[ChatbotSuggestedMess] = []
        if raw_items is not None:
            if not isinstance(raw_items, list):
                raise ChatbotError(502, "Chatbot service returned an invalid response")
            suggested_messes = [_parse_suggested_mess(item) for item in raw_items]

        raw_quick = data.get("quick_replies")
        quick_replies: list[str] = []
        if raw_quick is not None:
            if not isinstance(raw_quick, list):
                raise ChatbotError(502, "Chatbot service returned an invalid response")
            for item in raw_quick:
                parsed_item = _strict_optional_str(item)
                if parsed_item is None and not isinstance(item, str):
                    raise ChatbotError(502, "Chatbot service returned an invalid response")
                if parsed_item:
                    quick_replies.append(parsed_item)

        raw_mock = data.get("is_mock_data", False)
        if not isinstance(raw_mock, bool):
            raise ChatbotError(502, "Chatbot service returned an invalid response")

        response_session_id = (
            _strict_optional_str(data.get("session_id"))
            or _strict_optional_str(data.get("sessionid"))
            or request.session_id
        )

        return ChatbotReply(
            session_id=response_session_id,
            reply=reply_text,
            suggested_messes=suggested_messes,
            quick_replies=quick_replies,
            source="n8n",
            response_type=_strict_optional_str(data.get("type") if "type" in data else data.get("response_type")),
            is_mock_data=raw_mock,
        )


def _build_customer_activity_reply(
    *,
    tool_service: ChatbotToolService,
    current_user: User | None,
    session_id: str,
) -> ChatbotReply:
    if current_user is None or current_user.role != UserRole.CUSTOMER:
        return ChatbotReply(
            session_id=session_id,
            reply="Please sign in as a Customer to view your Orders, Subscriptions, Verified Visits, or Complaints.",
            suggested_messes=[],
            quick_replies=list(DEFAULT_DISCOVERY_QUICK_REPLIES),
            source="local_fallback",
            response_type="text",
            is_mock_data=False,
        )
    activity = tool_service.get_customer_activity(current_user)
    return ChatbotReply(
        session_id=session_id,
        reply=(
            f"You have {len(activity['active_orders'])} active order(s), "
            f"{len(activity['past_orders'])} past order(s), "
            f"{len(activity['subscriptions'])} subscription(s), "
            f"{len(activity['verified_visits'])} verified visit(s), and "
            f"{len(activity['complaints'])} complaint(s)."
        ),
        suggested_messes=[],
        quick_replies=list(DEFAULT_DISCOVERY_QUICK_REPLIES),
        source="local_fallback",
        response_type="customer_activity",
        is_mock_data=False,
    )


class LocalFallbackChatbotAdapter:
    """Deterministic offline ChatbotPort backed by real database queries."""

    def __init__(
        self,
        *,
        tool_service: ChatbotToolService | None = None,
        current_user: User | None = None,
    ) -> None:
        self._tool_service = tool_service
        self._current_user = current_user

    def send_message(self, request: ChatbotMessageRequest) -> ChatbotReply:
        if self._tool_service is None:
            return ChatbotReply(
                session_id=request.session_id,
                reply="The chatbot service is running in offline fallback mode without a database context.",
                suggested_messes=[],
                quick_replies=list(DEFAULT_DISCOVERY_QUICK_REPLIES),
                source="local_fallback",
                response_type="text",
                is_mock_data=False,
            )

        lower = request.message.lower()
        if any(k in lower for k in ACTIVITY_KEYWORDS):
            return _build_customer_activity_reply(
                tool_service=self._tool_service,
                current_user=self._current_user,
                session_id=request.session_id,
            )

        customer_id = (
            request.actor.user_id
            if request.actor.role == UserRole.CUSTOMER.value
            else None
        )
        filters = _extract_discovery_filters(
            request.message,
            request.location,
            customer_id=customer_id,
        )
        result = self._tool_service.discover_messes(filters, limit=5)
        messes = result["messes"]

        if not messes:
            scope = f" in {filters.locality}" if filters.locality else ""
            budget = f" under {_format_inr(float(filters.max_price))}" if filters.max_price is not None else ""
            return ChatbotReply(
                session_id=request.session_id,
                reply=f"I couldn't find any matching active Messes{scope}{budget}. Try increasing your budget or clearing a filter.",
                suggested_messes=[],
                quick_replies=list(DEFAULT_DISCOVERY_QUICK_REPLIES),
                source="local_fallback",
                response_type="text",
                is_mock_data=False,
            )

        suggested = [
            ChatbotSuggestedMess(
                id=m["mess_id"],
                slug=m["slug"],
                name=m["name"],
                effective_price=m["effective_price"],
                original_price=m["original_price"],
                applied_coupon=_parse_coupon_badge(m.get("applied_coupon")),
                distance_km=m["distance_km"],
                is_open=m["is_open"],
                locality=m["locality"],
                rating=m["rating"],
                dietary=m["dietary"],
                signature_thali_name=m["signature_thali_name"],
                verified_item_count=m["verified_item_count"],
            )
            for m in messes
        ]
        summary_bits: list[str] = [f"Found {len(suggested)} matching Mess option(s)"]
        if filters.locality:
            summary_bits.append(f"in {filters.locality}")
        if filters.max_price is not None:
            summary_bits.append(f"under {_format_inr(float(filters.max_price))}")
        summary = " ".join(summary_bits) + "."
        top = suggested[0]
        if top.effective_price is not None:
            summary += f" Top pick: {top.name} ({_format_inr(top.effective_price)} effective price)."

        return ChatbotReply(
            session_id=request.session_id,
            reply=summary,
            suggested_messes=suggested,
            quick_replies=list(DEFAULT_DISCOVERY_QUICK_REPLIES),
            source="local_fallback",
            response_type="mess_results",
            is_mock_data=False,
        )


def build_chatbot_adapter(settings: Settings) -> ChatbotPort:
    """Select n8n webhook adapter when configured, otherwise deterministic local fallback."""
    url = (settings.n8n_chatbot_webhook_url or "").strip()
    if url:
        return N8nWebhookChatbotAdapter(
            webhook_url=url,
            auth_token=settings.n8n_chatbot_auth_token,
            timeout_seconds=settings.n8n_chatbot_timeout_seconds,
        )
    return LocalFallbackChatbotAdapter()


class ChatbotService:
    """Orchestrates Customer & Mess Owner chatbot turns with ADR-0003 safety."""

    def __init__(
        self,
        *,
        db: Session,
        chatbot_port: ChatbotPort,
        intent_extractor: LLMIntentExtractor,
        stt_port: SpeechToTextPort,
        ocr_port: MenuOCRPort,
        cache: CachePort | None = None,
        tool_service: ChatbotToolService | None = None,
    ) -> None:
        self._db = db
        self._chatbot_port = chatbot_port
        self._intent_extractor = intent_extractor
        self._stt_port = stt_port
        self._ocr_port = ocr_port
        self._cache = cache
        self._tool_service = tool_service

    def _try_handle_owner_command(
        self,
        *,
        owner: User,
        message: str,
        session_id: str,
        mess_id: int | None,
    ) -> ChatbotReply | None:
        owned_messes = list(
            self._db.scalars(
                select(Mess).where(Mess.owner_id == owner.id).order_by(Mess.id.asc())
            ).all()
        )
        if not owned_messes:
            return None

        target_mess: Mess | None = None
        if mess_id is not None:
            target_mess = next((m for m in owned_messes if m.id == mess_id), None)
            if target_mess is None:
                return ChatbotReply(
                    session_id=session_id,
                    reply="You do not own the specified Mess. Please select one of your owned Messes.",
                    suggested_messes=[],
                    quick_replies=list(OWNER_DEFAULT_QUICK_REPLIES),
                    source="local_fallback",
                    response_type="text",
                    is_mock_data=False,
                )
        elif len(owned_messes) == 1:
            target_mess = owned_messes[0]

        # Owner analytics/mutations are handled in-process via OwnerAIAssistant
        # (n8n tool endpoints are customer-only read tools); unrecognized messages
        # fall through to ChatbotPort so owners can still use discovery Q&A.
        preview_intent = self._intent_extractor.extract_intent(
            command_text=message,
            source_type="text",
            context={"thalis": []},
        )
        if preview_intent.detected_action == "manual_review":
            return None

        if target_mess is None:
            names = ", ".join(f"{m.name} (ID {m.id})" for m in owned_messes)
            return ChatbotReply(
                session_id=session_id,
                reply=f"You manage multiple Messes ({names}). Please include mess_id so I can prepare the right proposal.",
                suggested_messes=[],
                quick_replies=list(OWNER_DEFAULT_QUICK_REPLIES),
                source="local_fallback",
                response_type="text",
                is_mock_data=False,
            )

        assistant = OwnerAIAssistant(
            db=self._db,
            intent_extractor=self._intent_extractor,
            stt_port=self._stt_port,
            ocr_port=self._ocr_port,
            cache=self._cache,
        )
        result = assistant.process_text_command(
            owner,
            mess_id=target_mess.id,
            text=message,
        )
        is_proposal = result.proposal is not None
        reply_text = result.answer or (
            f"Prepared a pending proposal ({result.detected_action}) for your approval. No live data was changed."
            if is_proposal
            else "Processed your request."
        )
        return ChatbotReply(
            session_id=session_id,
            reply=reply_text,
            suggested_messes=[],
            quick_replies=list(OWNER_DEFAULT_QUICK_REPLIES),
            source="local_fallback",
            response_type="owner_proposal" if is_proposal else "owner_query",
            is_mock_data=False,
            proposal=result.proposal,
        )

    def send_message(
        self,
        *,
        message: str,
        session_id: str,
        current_user: User | None,
        location: ChatbotLocationContext | None = None,
        mess_id: int | None = None,
    ) -> ChatbotReply:
        cleaned = message.strip()
        if not cleaned:
            raise ChatbotError(422, "Message cannot be empty")

        if current_user is not None and current_user.role == UserRole.OWNER:
            owner_reply = self._try_handle_owner_command(
                owner=current_user,
                message=cleaned,
                session_id=session_id,
                mess_id=mess_id,
            )
            if owner_reply is not None:
                return owner_reply

        # Handle personal activity queries in-process using the verified Customer JWT
        # so neither personal data nor Customer Bearer tokens are ever forwarded to n8n.
        if self._tool_service is not None and any(k in cleaned.lower() for k in ACTIVITY_KEYWORDS):
            return _build_customer_activity_reply(
                tool_service=self._tool_service,
                current_user=current_user,
                session_id=session_id,
            )

        actor = ChatbotActorContext(
            user_id=current_user.id if current_user is not None else None,
            role=current_user.role.value if current_user is not None else None,
        )
        port_request = ChatbotMessageRequest(
            message=cleaned,
            session_id=session_id,
            actor=actor,
            location=location,
        )
        return self._chatbot_port.send_message(port_request)
