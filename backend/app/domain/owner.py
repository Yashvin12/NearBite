"""Mess Owner Portal & AI Command Assistant domain module (ADR-0003, ADR-0004, ADR-0005).

All AI-extracted mutations (text, voice, or OCR) persist strictly as
``PendingChangeProposal`` rows and never touch live business tables until the
Mess Owner explicitly approves (optionally after inline edits), atomically
writing an immutable ``AuditLog`` entry and dispatching affected-customer
``Notification`` rows.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import utcnow
from app.db.models import (
    AuditLog,
    Complaint,
    ComplaintStatus,
    Coupon,
    CouponRedemption,
    DailyExpense,
    DietaryPreference,
    DiscountType,
    Favourite,
    InventoryItem,
    MealSlotType,
    MenuItem,
    Mess,
    Notification,
    Order,
    OrderStatus,
    PendingChangeProposal,
    ProposalSourceType,
    ProposalStatus,
    Subscription,
    SubscriptionStatus,
    Thali,
    User,
    VerifiedReview,
    WeeklyMenuEntry,
)
from app.domain.discovery import bump_discovery_cache
from app.domain.ports import (
    CachePort,
    ExtractedIntent,
    LLMIntentExtractor,
    MenuOCRPort,
    SpeechToTextPort,
)

ALLOWED_AUDIO_EXTENSIONS: tuple[str, ...] = (".wav", ".mp3", ".m4a", ".webm")
ALLOWED_OCR_EXTENSIONS: tuple[str, ...] = (".png", ".jpg", ".jpeg", ".webp", ".pdf")
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

READ_ONLY_ACTIONS = frozenset(
    {
        "query_weekly_sales",
        "query_most_ordered_thali",
    }
)

MUTATION_ACTIONS = frozenset(
    {
        "set_thali_price",
        "add_menu_item",
        "set_thali_availability",
        "create_coupon",
        "set_mess_closure",
        "manual_review",
    }
)


class OwnerError(Exception):
    """Domain error mapped cleanly to an HTTP status code and detail string."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _format_inr(amount: Decimal | float) -> str:
    value = Decimal(str(amount)).quantize(Decimal("0.01"))
    if value == value.to_integral_value():
        return f"₹{int(value)}"
    return f"₹{value}"


def _parse_decimal(raw: Any, field_name: str, *, allow_zero: bool = True) -> Decimal:
    if raw is None or raw == "":
        raise OwnerError(400, f"Missing required numeric field '{field_name}'")
    try:
        value = Decimal(str(raw)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise OwnerError(400, f"Invalid decimal value for '{field_name}'") from exc
    if value < 0 or (not allow_zero and value == 0):
        raise OwnerError(400, f"Field '{field_name}' must be {'positive' if not allow_zero else 'non-negative'}")
    return value


def _parse_int(raw: Any, field_name: str, *, minimum: int = 1, maximum: int | None = None) -> int:
    if raw is None or raw == "" or isinstance(raw, bool):
        raise OwnerError(400, f"Invalid integer value for '{field_name}'")
    try:
        value = int(raw)
    except (ValueError, TypeError) as exc:
        raise OwnerError(400, f"Invalid integer value for '{field_name}'") from exc
    if str(raw).strip() not in {str(value), f"{value}.0"}:
        raise OwnerError(400, f"Field '{field_name}' must be an integer")
    if value < minimum:
        raise OwnerError(400, f"Field '{field_name}' must be at least {minimum}")
    if maximum is not None and value > maximum:
        raise OwnerError(400, f"Field '{field_name}' cannot exceed {maximum}")
    return value


def _parse_bool(raw: Any, field_name: str) -> bool:
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, str):
        lowered = raw.strip().lower()
        if lowered in {"true", "1", "yes"}:
            return True
        if lowered in {"false", "0", "no"}:
            return False
    raise OwnerError(400, f"Field '{field_name}' must be a boolean")


def _parse_dietary(raw: Any) -> DietaryPreference:
    text = str(raw or "veg").strip().lower()
    mapping = {
        "veg": DietaryPreference.VEG,
        "vegetarian": DietaryPreference.VEG,
        "non-veg": DietaryPreference.NON_VEG,
        "non_veg": DietaryPreference.NON_VEG,
        "nonveg": DietaryPreference.NON_VEG,
        "jain": DietaryPreference.JAIN,
    }
    if text not in mapping:
        raise OwnerError(400, f"Invalid dietary preference '{raw}'")
    return mapping[text]


def _serialize_thali(thali: Thali) -> dict[str, Any]:
    return {
        "id": thali.id,
        "mess_id": thali.mess_id,
        "name": thali.name,
        "dietary_preference": thali.dietary_preference.value,
        "original_price": float(thali.original_price),
        "description": thali.description,
        "is_available": thali.is_available,
        "is_signature": thali.is_signature,
    }


def _serialize_menu_item(item: MenuItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "mess_id": item.mess_id,
        "name": item.name,
        "dietary_preference": item.dietary_preference.value,
        "quantity_note": item.quantity_note,
        "is_available": item.is_available,
    }


def _serialize_coupon(coupon: Coupon) -> dict[str, Any]:
    return {
        "id": coupon.id,
        "mess_id": coupon.mess_id,
        "code": coupon.code,
        "title": coupon.title,
        "discount_type": coupon.discount_type.value,
        "discount_value": float(coupon.discount_value),
        "max_discount_cap": float(coupon.max_discount_cap) if coupon.max_discount_cap is not None else None,
        "min_order_value": float(coupon.min_order_value),
        "applicable_categories": list(coupon.applicable_categories or []),
        "starts_at": coupon.starts_at.isoformat() if coupon.starts_at else None,
        "expires_at": coupon.expires_at.isoformat(),
        "usage_count": coupon.usage_count,
        "usage_limit": coupon.usage_limit,
        "per_customer_limit": coupon.per_customer_limit,
        "is_active": coupon.is_active,
    }


def _serialize_proposal(proposal: PendingChangeProposal, mess_name: str | None = None) -> dict[str, Any]:
    return {
        "id": proposal.id,
        "mess_id": proposal.mess_id,
        "mess_name": mess_name or (proposal.mess.name if proposal.mess else ""),
        "owner_id": proposal.owner_id,
        "source_type": proposal.source_type.value,
        "raw_command": proposal.raw_command,
        "detected_action": proposal.detected_action,
        "payload_json": dict(proposal.payload_json or {}),
        "before_state_json": dict(proposal.before_state_json or {}),
        "after_state_json": dict(proposal.after_state_json or {}),
        "uncertainty_flags_json": list(proposal.uncertainty_flags_json or []),
        "status": proposal.status.value,
        "created_at": _ensure_utc(proposal.created_at).isoformat(),
        "reviewed_at": _ensure_utc(proposal.reviewed_at).isoformat() if proposal.reviewed_at else None,
    }


def _serialize_audit_log(log: AuditLog, actor_name: str = "", mess_name: str | None = None) -> dict[str, Any]:
    return {
        "id": log.id,
        "actor_id": log.actor_id,
        "actor_name": actor_name,
        "mess_id": log.mess_id,
        "mess_name": mess_name,
        "action": log.action,
        "entity_type": log.entity_type,
        "entity_id": log.entity_id,
        "before_state_json": dict(log.before_state_json or {}),
        "after_state_json": dict(log.after_state_json or {}),
        "created_at": _ensure_utc(log.created_at).isoformat(),
    }


def _validate_extension(filename: str, allowed: tuple[str, ...], kind: str) -> None:
    lower = (filename or "").lower()
    if not any(lower.endswith(ext) for ext in allowed):
        allowed_str = ", ".join(allowed)
        raise OwnerError(400, f"Unsupported {kind} file type. Allowed formats: {allowed_str}")


def _record_audit_log(
    db: Session,
    *,
    actor_id: int,
    mess_id: int | None,
    action: str,
    entity_type: str,
    entity_id: str | int,
    before_state: dict[str, Any],
    after_state: dict[str, Any],
) -> AuditLog:
    entry = AuditLog(
        actor_id=actor_id,
        mess_id=mess_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        before_state_json=before_state,
        after_state_json=after_state,
    )
    db.add(entry)
    return entry


def _affected_customer_ids(db: Session, mess_id: int) -> set[int]:
    fav_ids = set(db.scalars(select(Favourite.customer_id).where(Favourite.mess_id == mess_id)).all())
    order_ids = set(db.scalars(select(Order.customer_id).where(Order.mess_id == mess_id)).all())
    sub_ids = set(
        db.scalars(
            select(Subscription.customer_id).where(
                Subscription.mess_id == mess_id,
                Subscription.status == SubscriptionStatus.ACTIVE,
            )
        ).all()
    )
    return fav_ids | order_ids | sub_ids


def _notify_customers(
    db: Session,
    *,
    mess_id: int,
    notification_type: str,
    title: str,
    body: str,
) -> int:
    customer_ids = _affected_customer_ids(db, mess_id)
    for customer_id in customer_ids:
        db.add(
            Notification(
                user_id=customer_id,
                notification_type=notification_type,
                title=title,
                body=body,
                is_read=False,
            )
        )
    return len(customer_ids)


def _require_owned_mess(db: Session, owner: User, mess_identifier: int | str) -> Mess:
    mess: Mess | None = None
    if isinstance(mess_identifier, int) or str(mess_identifier).isdigit():
        mess = db.get(Mess, int(mess_identifier))
    else:
        mess = db.scalar(select(Mess).where(Mess.slug == str(mess_identifier).strip()))
    if mess is None:
        raise OwnerError(404, "Mess not found")
    if mess.owner_id != owner.id:
        raise OwnerError(403, "You do not manage this mess")
    return mess


@dataclass(frozen=True)
class AICommandResult:
    source_type: str
    raw_command: str
    extracted_text: str
    language: str
    detected_action: str
    is_mutation: bool
    confidence: float
    provider: str
    uncertainty_flags: list[str]
    proposal: dict[str, Any] | None = None
    answer: str | None = None
    analytics_snapshot: dict[str, Any] | None = None


class OwnerAIAssistant:
    """Multimodal Mess Owner AI Command processor (ADR-0003, ADR-0004)."""

    def __init__(
        self,
        *,
        db: Session,
        intent_extractor: LLMIntentExtractor,
        stt_port: SpeechToTextPort,
        ocr_port: MenuOCRPort,
        cache: CachePort | None = None,
    ) -> None:
        self._db = db
        self._intent_extractor = intent_extractor
        self._stt_port = stt_port
        self._ocr_port = ocr_port
        self._cache = cache

    def process_text_command(
        self,
        owner: User,
        *,
        mess_id: int,
        text: str,
    ) -> AICommandResult:
        mess = _require_owned_mess(self._db, owner, mess_id)
        cleaned = (text or "").strip()
        if not cleaned:
            raise OwnerError(400, "Command text cannot be empty")
        return self._handle_extracted_text(
            owner=owner,
            mess=mess,
            source_type=ProposalSourceType.TEXT,
            raw_command=cleaned,
            extracted_text=cleaned,
            provider="direct-text",
            extra_flags=[],
        )

    def process_voice_command(
        self,
        owner: User,
        *,
        mess_id: int,
        audio_bytes: bytes,
        filename: str,
        content_type: str | None = None,
    ) -> AICommandResult:
        mess = _require_owned_mess(self._db, owner, mess_id)
        _validate_extension(filename, ALLOWED_AUDIO_EXTENSIONS, "audio")
        if not audio_bytes:
            raise OwnerError(400, "Uploaded audio file is empty")
        if len(audio_bytes) > MAX_UPLOAD_BYTES:
            raise OwnerError(413, "Audio file exceeds maximum size of 10 MB")

        transcription = self._stt_port.transcribe(
            audio_bytes=audio_bytes,
            filename=filename,
            content_type=content_type,
        )
        raw_label = transcription.text or f"[audio:{filename}]"
        return self._handle_extracted_text(
            owner=owner,
            mess=mess,
            source_type=ProposalSourceType.VOICE,
            raw_command=raw_label,
            extracted_text=transcription.text,
            provider=transcription.provider,
            extra_flags=list(transcription.uncertainty_flags),
            language_hint=transcription.language,
        )

    def process_ocr_command(
        self,
        owner: User,
        *,
        mess_id: int,
        file_bytes: bytes,
        filename: str,
        content_type: str | None = None,
    ) -> AICommandResult:
        mess = _require_owned_mess(self._db, owner, mess_id)
        _validate_extension(filename, ALLOWED_OCR_EXTENSIONS, "menu image/PDF")
        if not file_bytes:
            raise OwnerError(400, "Uploaded menu file is empty")
        if len(file_bytes) > MAX_UPLOAD_BYTES:
            raise OwnerError(413, "Menu file exceeds maximum size of 10 MB")

        ocr_result = self._ocr_port.extract_menu_text(
            file_bytes=file_bytes,
            filename=filename,
            content_type=content_type,
        )
        raw_label = ocr_result.text or f"[ocr:{filename}]"
        return self._handle_extracted_text(
            owner=owner,
            mess=mess,
            source_type=ProposalSourceType.OCR,
            raw_command=raw_label,
            extracted_text=ocr_result.text,
            provider=ocr_result.provider,
            extra_flags=list(ocr_result.uncertainty_flags),
            language_hint=ocr_result.language,
        )

    def _build_mess_context(self, mess: Mess) -> dict[str, Any]:
        thalis = self._db.scalars(select(Thali).where(Thali.mess_id == mess.id).order_by(Thali.id)).all()
        menu_items = self._db.scalars(
            select(MenuItem).where(MenuItem.mess_id == mess.id).order_by(MenuItem.id)
        ).all()
        return {
            "mess_id": mess.id,
            "mess_name": mess.name,
            "is_open": mess.is_open,
            "thalis": [
                {
                    "id": t.id,
                    "name": t.name,
                    "dietary_preference": t.dietary_preference.value,
                    "original_price": float(t.original_price),
                    "is_available": t.is_available,
                }
                for t in thalis
            ],
            "menu_items": [
                {
                    "id": m.id,
                    "name": m.name,
                    "dietary_preference": m.dietary_preference.value,
                    "is_available": m.is_available,
                }
                for m in menu_items
            ],
        }

    def _handle_extracted_text(
        self,
        *,
        owner: User,
        mess: Mess,
        source_type: ProposalSourceType,
        raw_command: str,
        extracted_text: str,
        provider: str,
        extra_flags: list[str],
        language_hint: str | None = None,
    ) -> AICommandResult:
        context = self._build_mess_context(mess)
        intent = self._intent_extractor.extract_intent(
            command_text=extracted_text,
            source_type=source_type.value,
            context=context,
        )
        merged_flags = list(dict.fromkeys([*extra_flags, *intent.uncertainty_flags]))
        language = intent.language or language_hint or "en"
        is_mutation = intent.detected_action in MUTATION_ACTIONS or intent.detected_action not in READ_ONLY_ACTIONS

        if not is_mutation:
            answer, snapshot = self._execute_read_only_query(mess=mess, intent=intent, language=language)
            return AICommandResult(
                source_type=source_type.value,
                raw_command=raw_command,
                extracted_text=extracted_text,
                language=language,
                detected_action=intent.detected_action,
                is_mutation=False,
                confidence=intent.confidence,
                provider=provider,
                uncertainty_flags=merged_flags,
                proposal=None,
                answer=answer,
                analytics_snapshot=snapshot,
            )

        before_state, after_state, payload, diff_flags = self._build_proposal_diff(
            mess=mess,
            intent=intent,
        )
        all_flags = list(dict.fromkeys([*merged_flags, *diff_flags]))

        proposal = PendingChangeProposal(
            mess_id=mess.id,
            owner_id=owner.id,
            source_type=source_type,
            raw_command=raw_command,
            detected_action=intent.detected_action,
            payload_json=payload,
            before_state_json=before_state,
            after_state_json=after_state,
            uncertainty_flags_json=all_flags,
            status=ProposalStatus.PENDING,
        )
        self._db.add(proposal)
        self._db.commit()
        self._db.refresh(proposal)

        return AICommandResult(
            source_type=source_type.value,
            raw_command=raw_command,
            extracted_text=extracted_text,
            language=language,
            detected_action=intent.detected_action,
            is_mutation=True,
            confidence=intent.confidence,
            provider=provider,
            uncertainty_flags=all_flags,
            proposal=_serialize_proposal(proposal, mess_name=mess.name),
            answer=None,
            analytics_snapshot=None,
        )

    def _execute_read_only_query(
        self,
        *,
        mess: Mess,
        intent: ExtractedIntent,
        language: str,
    ) -> tuple[str, dict[str, Any]]:
        now = utcnow()
        if intent.detected_action == "query_weekly_sales":
            week_start = now - timedelta(days=7)
            orders = self._db.scalars(
                select(Order).where(
                    Order.mess_id == mess.id,
                    Order.status != OrderStatus.CANCELLED,
                    Order.created_at >= week_start,
                )
            ).all()
            revenue = sum((o.final_price for o in orders), Decimal("0.00"))
            order_count = len(orders)
            snapshot = {
                "window_days": 7,
                "weekly_revenue": float(revenue),
                "order_count": order_count,
                "mess_id": mess.id,
                "mess_name": mess.name,
            }
            if language == "mr":
                answer = f"मागील 7 दिवसांत {mess.name} ची विक्री {_format_inr(revenue)} आहे ({order_count} ऑर्डर)."
            elif language == "hi":
                answer = f"पिछले 7 दिनों में {mess.name} की बिक्री {_format_inr(revenue)} है ({order_count} ऑर्डर)।"
            else:
                answer = f"Weekly sales for {mess.name}: {_format_inr(revenue)} across {order_count} orders (last 7 days)."
            return answer, snapshot

        if intent.detected_action == "query_most_ordered_thali":
            rows = self._db.execute(
                select(Thali.id, Thali.name, func.count(Order.id).label("cnt"), func.coalesce(func.sum(Order.final_price), 0).label("rev"))
                .join(Order, Order.thali_id == Thali.id)
                .where(Order.mess_id == mess.id, Order.status != OrderStatus.CANCELLED)
                .group_by(Thali.id, Thali.name)
                .order_by(func.count(Order.id).desc())
            ).all()
            if not rows:
                snapshot = {"mess_id": mess.id, "mess_name": mess.name, "top_thali": None, "order_count": 0}
                if language == "mr":
                    return f"{mess.name} साठी अद्याप कोणतीही ऑर्डर नाही.", snapshot
                if language == "hi":
                    return f"{mess.name} के लिए अभी कोई ऑर्डर नहीं है।", snapshot
                return f"No non-cancelled orders recorded yet for {mess.name}.", snapshot

            top = rows[0]
            snapshot = {
                "mess_id": mess.id,
                "mess_name": mess.name,
                "top_thali": top.name,
                "thali_id": top.id,
                "order_count": int(top.cnt),
                "revenue": float(Decimal(str(top.rev))),
            }
            if language == "mr":
                answer = f"सर्वात जास्त ऑर्डर झालेली थाळी: {top.name} ({int(top.cnt)} ऑर्डर, {_format_inr(top.rev)})."
            elif language == "hi":
                answer = f"सबसे ज़्यादा ऑर्डर हुई थाली: {top.name} ({int(top.cnt)} ऑर्डर, {_format_inr(top.rev)})।"
            else:
                answer = f"Most ordered thali at {mess.name}: {top.name} ({int(top.cnt)} orders, {_format_inr(top.rev)})."
            return answer, snapshot

        return "Query action is not supported.", {}

    def _build_proposal_diff(
        self,
        *,
        mess: Mess,
        intent: ExtractedIntent,
    ) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], list[str]]:
        action = intent.detected_action
        payload = dict(intent.payload)
        flags: list[str] = []

        if action == "set_thali_price":
            thali = self._resolve_thali_for_proposal(mess.id, payload)
            before = _serialize_thali(thali) if thali else {}
            after = dict(before)
            if thali:
                payload["thali_id"] = thali.id
                payload["thali_name"] = thali.name
                after["original_price"] = payload.get("original_price")
            else:
                flags.append("thali_not_found")
                after = {"original_price": payload.get("original_price")}
            return before, after, payload, flags

        if action == "set_thali_availability":
            thali = self._resolve_thali_for_proposal(mess.id, payload)
            before = _serialize_thali(thali) if thali else {}
            after = dict(before)
            if thali:
                payload["thali_id"] = thali.id
                payload["thali_name"] = thali.name
                after["is_available"] = bool(payload.get("is_available", False))
            else:
                flags.append("thali_not_found")
                after = {"is_available": bool(payload.get("is_available", False))}
            return before, after, payload, flags

        if action == "add_menu_item":
            existing_names = self._db.scalars(
                select(MenuItem.name).where(MenuItem.mess_id == mess.id).order_by(MenuItem.name)
            ).all()
            items = list(payload.get("items") or [])
            before = {"existing_menu_items": list(existing_names), "count": len(existing_names)}
            after = {
                "existing_menu_items": list(existing_names),
                "added_items": items,
                "count": len(existing_names) + len(items),
            }
            return before, after, payload, flags

        if action == "create_coupon":
            code = str(payload.get("code") or "").upper()
            existing = self._db.scalar(
                select(Coupon).where(Coupon.mess_id == mess.id, Coupon.code == code)
            )
            before = _serialize_coupon(existing) if existing else {"exists": False, "code": code}
            after = {
                "code": code,
                "title": payload.get("title", ""),
                "discount_type": payload.get("discount_type", "flat"),
                "discount_value": payload.get("discount_value", 0),
                "min_order_value": payload.get("min_order_value", 0),
                "max_discount_cap": payload.get("max_discount_cap"),
                "expiry_days": payload.get("expiry_days", 7),
                "usage_limit": payload.get("usage_limit", 100),
                "per_customer_limit": payload.get("per_customer_limit", 1),
                "is_active": True,
            }
            if existing:
                flags.append("coupon_code_already_exists")
            return before, after, payload, flags

        if action == "set_mess_closure":
            before = {"mess_id": mess.id, "name": mess.name, "is_open": mess.is_open}
            after = {
                "mess_id": mess.id,
                "name": mess.name,
                "is_open": bool(payload.get("is_open", False)),
                "reason": payload.get("reason"),
            }
            return before, after, payload, flags

        return (
            {"mess_id": mess.id},
            {"manual_review": True, "payload": payload},
            payload,
            ["manual_review_required"],
        )

    def _resolve_thali_for_proposal(self, mess_id: int, payload: dict[str, Any]) -> Thali | None:
        thali_id = payload.get("thali_id")
        if thali_id is not None:
            thali = self._db.get(Thali, int(thali_id))
            if thali is not None and thali.mess_id == mess_id:
                return thali
        thali_name = str(payload.get("thali_name") or "").strip().lower()
        if thali_name:
            thalis = self._db.scalars(select(Thali).where(Thali.mess_id == mess_id)).all()
            for thali in thalis:
                if thali.name.lower() == thali_name:
                    return thali
        return None


class OwnerPortalService:
    """Direct Mess Owner operations, proposal approval/rejection, and analytics."""

    def __init__(self, db: Session, cache: CachePort | None = None) -> None:
        self._db = db
        self._cache = cache

    # ------------------------------------------------------------------
    # Owned Messes
    # ------------------------------------------------------------------

    def list_owned_messes(self, owner: User) -> list[dict[str, Any]]:
        messes = self._db.scalars(
            select(Mess).where(Mess.owner_id == owner.id).order_by(Mess.id)
        ).all()
        result: list[dict[str, Any]] = []
        for mess in messes:
            pending_count = int(
                self._db.scalar(
                    select(func.count(PendingChangeProposal.id)).where(
                        PendingChangeProposal.mess_id == mess.id,
                        PendingChangeProposal.status == ProposalStatus.PENDING,
                    )
                )
                or 0
            )
            open_complaints = int(
                self._db.scalar(
                    select(func.count(Complaint.id)).where(
                        Complaint.mess_id == mess.id,
                        Complaint.status.in_([ComplaintStatus.OPEN, ComplaintStatus.INVESTIGATING]),
                    )
                )
                or 0
            )
            low_stock_count = int(
                self._db.scalar(
                    select(func.count(InventoryItem.id)).where(
                        InventoryItem.mess_id == mess.id,
                        InventoryItem.quantity <= InventoryItem.reorder_threshold,
                    )
                )
                or 0
            )
            result.append(
                {
                    "id": mess.id,
                    "slug": mess.slug,
                    "name": mess.name,
                    "locality": mess.locality,
                    "address": mess.address,
                    "timings": mess.timings,
                    "closes_at": mess.closes_at,
                    "is_open": mess.is_open,
                    "is_verified": mess.is_verified,
                    "verification_status": mess.verification_status.value,
                    "pending_proposal_count": pending_count,
                    "open_complaint_count": open_complaints,
                    "low_stock_count": low_stock_count,
                }
            )
        return result

    def _owned_mess_ids(self, owner: User) -> list[int]:
        return list(self._db.scalars(select(Mess.id).where(Mess.owner_id == owner.id)).all())

    # ------------------------------------------------------------------
    # Proposals: List, Approve (with optional inline edits), Reject
    # ------------------------------------------------------------------

    def list_proposals(
        self,
        owner: User,
        *,
        mess_id: int | None = None,
        status: ProposalStatus | None = None,
    ) -> list[dict[str, Any]]:
        if mess_id is not None:
            _require_owned_mess(self._db, owner, mess_id)
            mess_ids = [mess_id]
        else:
            mess_ids = self._owned_mess_ids(owner)
        if not mess_ids:
            return []

        stmt = select(PendingChangeProposal).where(PendingChangeProposal.mess_id.in_(mess_ids))
        if status is not None:
            stmt = stmt.where(PendingChangeProposal.status == status)
        stmt = stmt.order_by(PendingChangeProposal.created_at.desc(), PendingChangeProposal.id.desc())
        proposals = self._db.scalars(stmt).all()
        mess_names = {
            m.id: m.name
            for m in self._db.scalars(select(Mess).where(Mess.id.in_(mess_ids))).all()
        }
        return [_serialize_proposal(p, mess_name=mess_names.get(p.mess_id, "")) for p in proposals]

    def approve_proposal(
        self,
        owner: User,
        *,
        proposal_id: int,
        edited_payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        proposal = self._db.get(PendingChangeProposal, proposal_id)
        if proposal is None:
            raise OwnerError(404, "Change proposal not found")
        mess = _require_owned_mess(self._db, owner, proposal.mess_id)
        if proposal.status != ProposalStatus.PENDING:
            raise OwnerError(409, f"Proposal has already been {proposal.status.value}")

        final_payload = dict(proposal.payload_json or {})
        if edited_payload:
            final_payload.update(edited_payload)

        action = proposal.detected_action
        notifications_sent = 0
        entity_type = "mess"
        entity_id: str | int = mess.id
        before_state: dict[str, Any] = dict(proposal.before_state_json or {})
        after_state: dict[str, Any] = {}

        if action == "set_thali_price":
            thali_id = _parse_int(final_payload.get("thali_id"), "thali_id", minimum=1)
            thali = self._db.get(Thali, thali_id)
            if thali is None or thali.mess_id != mess.id:
                raise OwnerError(404, "Target thali not found in this mess")
            new_price = _parse_decimal(final_payload.get("original_price"), "original_price", allow_zero=False)
            old_price = thali.original_price
            before_state = _serialize_thali(thali)
            thali.original_price = new_price
            self._db.flush()
            after_state = _serialize_thali(thali)
            entity_type = "thali"
            entity_id = thali.id
            if new_price < old_price:
                notifications_sent = _notify_customers(
                    self._db,
                    mess_id=mess.id,
                    notification_type="price_drop",
                    title=f"Price drop at {mess.name}",
                    body=(
                        f"{thali.name} dropped from {_format_inr(old_price)} "
                        f"to {_format_inr(new_price)}."
                    ),
                )

        elif action == "set_thali_availability":
            thali_id = _parse_int(final_payload.get("thali_id"), "thali_id", minimum=1)
            thali = self._db.get(Thali, thali_id)
            if thali is None or thali.mess_id != mess.id:
                raise OwnerError(404, "Target thali not found in this mess")
            if "is_available" not in final_payload:
                raise OwnerError(400, "Missing 'is_available' field")
            before_state = _serialize_thali(thali)
            thali.is_available = _parse_bool(final_payload["is_available"], "is_available")
            self._db.flush()
            after_state = _serialize_thali(thali)
            entity_type = "thali"
            entity_id = thali.id

        elif action == "add_menu_item":
            items = final_payload.get("items")
            if not isinstance(items, list) or not items:
                if final_payload.get("name"):
                    items = [final_payload]
                else:
                    raise OwnerError(400, "At least one menu item is required to approve")
            created_items: list[dict[str, Any]] = []
            for raw_item in items:
                if not isinstance(raw_item, dict):
                    raise OwnerError(400, "Each menu item must be an object")
                name = str(raw_item.get("name") or "").strip()
                if len(name) < 2:
                    raise OwnerError(400, "Menu item name must be at least 2 characters")
                dietary = _parse_dietary(raw_item.get("dietary_preference"))
                qty_note = str(raw_item.get("quantity_note")).strip() if raw_item.get("quantity_note") else None
                menu_item = MenuItem(
                    mess_id=mess.id,
                    name=name,
                    dietary_preference=dietary,
                    quantity_note=qty_note,
                    is_available=bool(raw_item.get("is_available", True)),
                )
                self._db.add(menu_item)
                self._db.flush()
                created_items.append(_serialize_menu_item(menu_item))
            after_state = {"added_items": created_items, "count": len(created_items)}
            entity_type = "menu_item"
            entity_id = ",".join(str(i["id"]) for i in created_items)

        elif action == "create_coupon":
            code = str(final_payload.get("code") or "").strip().upper()
            discount_type_raw = str(final_payload.get("discount_type") or "flat").lower()
            if discount_type_raw not in {"flat", "percent"}:
                raise OwnerError(400, "discount_type must be 'flat' or 'percent'")
            discount_type = DiscountType(discount_type_raw)
            discount_value = _parse_decimal(final_payload.get("discount_value"), "discount_value", allow_zero=False)
            min_order_value = _parse_decimal(final_payload.get("min_order_value", 0), "min_order_value")
            raw_cap = final_payload.get("max_discount_cap")
            max_cap = _parse_decimal(raw_cap, "max_discount_cap", allow_zero=False) if raw_cap not in (None, "") else None
            expiry_days = _parse_int(final_payload.get("expiry_days", 7), "expiry_days", minimum=1, maximum=365)
            usage_limit = _parse_int(final_payload.get("usage_limit", 100), "usage_limit", minimum=1, maximum=100000)
            per_customer_limit = _parse_int(final_payload.get("per_customer_limit", 1), "per_customer_limit", minimum=1, maximum=1000)
            title = str(
                final_payload.get("title")
                or (
                    f"{int(discount_value)}% off"
                    if discount_type == DiscountType.PERCENT
                    else f"Flat {_format_inr(discount_value)} off"
                )
            )
            coupon, notifications_sent = self._create_coupon_record(
                mess=mess,
                code=code,
                title=title,
                discount_type=discount_type,
                discount_value=discount_value,
                min_order_value=min_order_value,
                max_discount_cap=max_cap,
                applicable_categories=list(final_payload.get("applicable_categories") or []),
                expires_at=utcnow() + timedelta(days=expiry_days),
                usage_limit=usage_limit,
                per_customer_limit=per_customer_limit,
                is_active=True,
            )
            before_state = {"exists": False, "code": coupon.code}
            after_state = _serialize_coupon(coupon)
            entity_type = "coupon"
            entity_id = coupon.id

        elif action == "set_mess_closure":
            if "is_open" not in final_payload:
                raise OwnerError(400, "Missing 'is_open' field")
            before_state = {"mess_id": mess.id, "name": mess.name, "is_open": mess.is_open}
            mess.is_open = _parse_bool(final_payload["is_open"], "is_open")
            self._db.flush()
            after_state = {
                "mess_id": mess.id,
                "name": mess.name,
                "is_open": mess.is_open,
                "reason": final_payload.get("reason"),
            }
            entity_type = "mess"
            entity_id = mess.id

        else:
            raise OwnerError(
                400,
                f"Proposal action '{action}' requires manual handling and cannot auto-apply; please reject or update directly.",
            )

        proposal.payload_json = final_payload
        proposal.before_state_json = before_state
        proposal.after_state_json = after_state
        proposal.status = ProposalStatus.APPROVED
        proposal.reviewed_at = utcnow()

        audit = _record_audit_log(
            self._db,
            actor_id=owner.id,
            mess_id=mess.id,
            action=f"proposal_approved:{action}",
            entity_type=entity_type,
            entity_id=entity_id,
            before_state=before_state,
            after_state=after_state,
        )
        self._db.commit()
        self._db.refresh(proposal)
        self._db.refresh(audit)
        bump_discovery_cache(self._cache)

        return {
            "proposal": _serialize_proposal(proposal, mess_name=mess.name),
            "audit_log": _serialize_audit_log(audit, actor_name=owner.full_name, mess_name=mess.name),
            "notifications_sent": notifications_sent,
        }

    def reject_proposal(
        self,
        owner: User,
        *,
        proposal_id: int,
        reason: str | None = None,
    ) -> dict[str, Any]:
        proposal = self._db.get(PendingChangeProposal, proposal_id)
        if proposal is None:
            raise OwnerError(404, "Change proposal not found")
        mess = _require_owned_mess(self._db, owner, proposal.mess_id)
        if proposal.status != ProposalStatus.PENDING:
            raise OwnerError(409, f"Proposal has already been {proposal.status.value}")

        proposal.status = ProposalStatus.REJECTED
        proposal.reviewed_at = utcnow()
        if reason:
            flags = list(proposal.uncertainty_flags_json or [])
            flags.append(f"rejected_reason:{reason.strip()}")
            proposal.uncertainty_flags_json = flags

        audit = _record_audit_log(
            self._db,
            actor_id=owner.id,
            mess_id=mess.id,
            action=f"proposal_rejected:{proposal.detected_action}",
            entity_type="pending_change_proposal",
            entity_id=proposal.id,
            before_state={"status": ProposalStatus.PENDING.value},
            after_state={"status": ProposalStatus.REJECTED.value, "reason": reason},
        )
        self._db.commit()
        self._db.refresh(proposal)
        self._db.refresh(audit)
        return {
            "proposal": _serialize_proposal(proposal, mess_name=mess.name),
            "audit_log": _serialize_audit_log(audit, actor_name=owner.full_name, mess_name=mess.name),
        }

    # ------------------------------------------------------------------
    # Direct Mess Closure, Menu Items, Thalis, Weekly Menu, Coupons
    # ------------------------------------------------------------------

    def update_mess_closure(
        self,
        owner: User,
        *,
        mess_id: int,
        is_open: bool,
        reason: str | None = None,
    ) -> dict[str, Any]:
        mess = _require_owned_mess(self._db, owner, mess_id)
        before = {"mess_id": mess.id, "is_open": mess.is_open}
        mess.is_open = is_open
        after = {"mess_id": mess.id, "is_open": mess.is_open, "reason": reason}
        _record_audit_log(
            self._db,
            actor_id=owner.id,
            mess_id=mess.id,
            action="mess_closure_updated",
            entity_type="mess",
            entity_id=mess.id,
            before_state=before,
            after_state=after,
        )
        self._db.commit()
        self._db.refresh(mess)
        bump_discovery_cache(self._cache)
        return {"mess_id": mess.id, "name": mess.name, "is_open": mess.is_open, "reason": reason}

    def list_menu_items(self, owner: User, *, mess_id: int) -> list[dict[str, Any]]:
        mess = _require_owned_mess(self._db, owner, mess_id)
        items = self._db.scalars(
            select(MenuItem).where(MenuItem.mess_id == mess.id).order_by(MenuItem.id.desc())
        ).all()
        return [_serialize_menu_item(item) for item in items]

    def create_menu_item(
        self,
        owner: User,
        *,
        mess_id: int,
        name: str,
        dietary_preference: DietaryPreference,
        quantity_note: str | None = None,
        is_available: bool = True,
    ) -> dict[str, Any]:
        mess = _require_owned_mess(self._db, owner, mess_id)
        item = MenuItem(
            mess_id=mess.id,
            name=name.strip(),
            dietary_preference=dietary_preference,
            quantity_note=quantity_note.strip() if quantity_note else None,
            is_available=is_available,
        )
        self._db.add(item)
        self._db.flush()
        after = _serialize_menu_item(item)
        _record_audit_log(
            self._db,
            actor_id=owner.id,
            mess_id=mess.id,
            action="menu_item_created",
            entity_type="menu_item",
            entity_id=item.id,
            before_state={},
            after_state=after,
        )
        self._db.commit()
        bump_discovery_cache(self._cache)
        return after

    def update_menu_item(
        self,
        owner: User,
        *,
        item_id: int,
        name: str | None = None,
        dietary_preference: DietaryPreference | None = None,
        quantity_note: str | None = None,
        is_available: bool | None = None,
    ) -> dict[str, Any]:
        item = self._db.get(MenuItem, item_id)
        if item is None:
            raise OwnerError(404, "Menu item not found")
        mess = _require_owned_mess(self._db, owner, item.mess_id)
        before = _serialize_menu_item(item)
        if name is not None:
            item.name = name.strip()
        if dietary_preference is not None:
            item.dietary_preference = dietary_preference
        if quantity_note is not None:
            item.quantity_note = quantity_note.strip() or None
        if is_available is not None:
            item.is_available = is_available
        self._db.flush()
        after = _serialize_menu_item(item)
        _record_audit_log(
            self._db,
            actor_id=owner.id,
            mess_id=mess.id,
            action="menu_item_updated",
            entity_type="menu_item",
            entity_id=item.id,
            before_state=before,
            after_state=after,
        )
        self._db.commit()
        bump_discovery_cache(self._cache)
        return after

    def delete_menu_item(self, owner: User, *, item_id: int) -> None:
        item = self._db.get(MenuItem, item_id)
        if item is None:
            raise OwnerError(404, "Menu item not found")
        mess = _require_owned_mess(self._db, owner, item.mess_id)
        before = _serialize_menu_item(item)
        self._db.delete(item)
        _record_audit_log(
            self._db,
            actor_id=owner.id,
            mess_id=mess.id,
            action="menu_item_deleted",
            entity_type="menu_item",
            entity_id=item_id,
            before_state=before,
            after_state={},
        )
        self._db.commit()
        bump_discovery_cache(self._cache)

    def list_thalis(self, owner: User, *, mess_id: int) -> list[dict[str, Any]]:
        mess = _require_owned_mess(self._db, owner, mess_id)
        thalis = self._db.scalars(
            select(Thali).where(Thali.mess_id == mess.id).order_by(Thali.id)
        ).all()
        return [_serialize_thali(t) for t in thalis]

    def create_thali(
        self,
        owner: User,
        *,
        mess_id: int,
        name: str,
        dietary_preference: DietaryPreference,
        original_price: Decimal,
        description: str | None = None,
        is_available: bool = True,
        is_signature: bool = False,
    ) -> dict[str, Any]:
        mess = _require_owned_mess(self._db, owner, mess_id)
        thali = Thali(
            mess_id=mess.id,
            name=name.strip(),
            dietary_preference=dietary_preference,
            original_price=original_price.quantize(Decimal("0.01")),
            description=description.strip() if description else None,
            is_available=is_available,
            is_signature=is_signature,
        )
        self._db.add(thali)
        self._db.flush()
        after = _serialize_thali(thali)
        _record_audit_log(
            self._db,
            actor_id=owner.id,
            mess_id=mess.id,
            action="thali_created",
            entity_type="thali",
            entity_id=thali.id,
            before_state={},
            after_state=after,
        )
        self._db.commit()
        bump_discovery_cache(self._cache)
        return after

    def update_thali(
        self,
        owner: User,
        *,
        thali_id: int,
        name: str | None = None,
        dietary_preference: DietaryPreference | None = None,
        original_price: Decimal | None = None,
        description: str | None = None,
        is_available: bool | None = None,
        is_signature: bool | None = None,
    ) -> dict[str, Any]:
        thali = self._db.get(Thali, thali_id)
        if thali is None:
            raise OwnerError(404, "Thali not found")
        mess = _require_owned_mess(self._db, owner, thali.mess_id)
        before = _serialize_thali(thali)
        old_price = thali.original_price

        if name is not None:
            thali.name = name.strip()
        if dietary_preference is not None:
            thali.dietary_preference = dietary_preference
        if original_price is not None:
            thali.original_price = original_price.quantize(Decimal("0.01"))
        if description is not None:
            thali.description = description.strip() or None
        if is_available is not None:
            thali.is_available = is_available
        if is_signature is not None:
            thali.is_signature = is_signature

        self._db.flush()
        after = _serialize_thali(thali)
        if original_price is not None and thali.original_price < old_price:
            _notify_customers(
                self._db,
                mess_id=mess.id,
                notification_type="price_drop",
                title=f"Price drop at {mess.name}",
                body=f"{thali.name} dropped from {_format_inr(old_price)} to {_format_inr(thali.original_price)}.",
            )
        _record_audit_log(
            self._db,
            actor_id=owner.id,
            mess_id=mess.id,
            action="thali_updated",
            entity_type="thali",
            entity_id=thali.id,
            before_state=before,
            after_state=after,
        )
        self._db.commit()
        bump_discovery_cache(self._cache)
        return after

    def list_weekly_menu(self, owner: User, *, mess_id: int) -> list[dict[str, Any]]:
        mess = _require_owned_mess(self._db, owner, mess_id)
        entries = self._db.scalars(
            select(WeeklyMenuEntry)
            .where(WeeklyMenuEntry.mess_id == mess.id)
            .order_by(WeeklyMenuEntry.day_of_week, WeeklyMenuEntry.meal_slot)
        ).all()
        return [
            {
                "id": e.id,
                "mess_id": e.mess_id,
                "thali_id": e.thali_id,
                "day_of_week": e.day_of_week,
                "meal_slot": e.meal_slot.value,
                "time_window": e.time_window,
                "dietary_preference": e.dietary_preference.value,
                "items_summary": list(e.items_summary or []),
                "quantity_note": e.quantity_note,
            }
            for e in entries
        ]

    def upsert_weekly_menu_entry(
        self,
        owner: User,
        *,
        mess_id: int,
        day_of_week: int,
        meal_slot: MealSlotType,
        time_window: str,
        dietary_preference: DietaryPreference,
        items_summary: list[str],
        thali_id: int | None = None,
        quantity_note: str | None = None,
    ) -> dict[str, Any]:
        mess = _require_owned_mess(self._db, owner, mess_id)
        if thali_id is not None:
            thali = self._db.get(Thali, thali_id)
            if thali is None or thali.mess_id != mess.id:
                raise OwnerError(404, "Thali not found in this mess")
        existing = self._db.scalar(
            select(WeeklyMenuEntry).where(
                WeeklyMenuEntry.mess_id == mess.id,
                WeeklyMenuEntry.day_of_week == day_of_week,
                WeeklyMenuEntry.meal_slot == meal_slot,
            )
        )
        before: dict[str, Any] = {}
        if existing is None:
            existing = WeeklyMenuEntry(
                mess_id=mess.id,
                day_of_week=day_of_week,
                meal_slot=meal_slot,
                time_window=time_window.strip(),
                dietary_preference=dietary_preference,
                items_summary=[i.strip() for i in items_summary if i.strip()],
                thali_id=thali_id,
                quantity_note=quantity_note.strip() if quantity_note else None,
            )
            self._db.add(existing)
        else:
            before = {
                "day_of_week": existing.day_of_week,
                "meal_slot": existing.meal_slot.value,
                "items_summary": list(existing.items_summary or []),
            }
            existing.time_window = time_window.strip()
            existing.dietary_preference = dietary_preference
            existing.items_summary = [i.strip() for i in items_summary if i.strip()]
            existing.thali_id = thali_id
            existing.quantity_note = quantity_note.strip() if quantity_note else None
        self._db.flush()
        after = {
            "id": existing.id,
            "mess_id": existing.mess_id,
            "thali_id": existing.thali_id,
            "day_of_week": existing.day_of_week,
            "meal_slot": existing.meal_slot.value,
            "time_window": existing.time_window,
            "dietary_preference": existing.dietary_preference.value,
            "items_summary": list(existing.items_summary or []),
            "quantity_note": existing.quantity_note,
        }
        _record_audit_log(
            self._db,
            actor_id=owner.id,
            mess_id=mess.id,
            action="weekly_menu_upserted",
            entity_type="weekly_menu_entry",
            entity_id=existing.id,
            before_state=before,
            after_state=after,
        )
        self._db.commit()
        bump_discovery_cache(self._cache)
        return after

    def list_coupons(self, owner: User, *, mess_id: int) -> list[dict[str, Any]]:
        mess = _require_owned_mess(self._db, owner, mess_id)
        coupons = self._db.scalars(
            select(Coupon).where(Coupon.mess_id == mess.id).order_by(Coupon.created_at.desc(), Coupon.id.desc())
        ).all()
        return [_serialize_coupon(c) for c in coupons]

    def _create_coupon_record(
        self,
        *,
        mess: Mess,
        code: str,
        title: str,
        discount_type: DiscountType,
        discount_value: Decimal,
        min_order_value: Decimal = Decimal("0.00"),
        max_discount_cap: Decimal | None = None,
        applicable_categories: list[str] | None = None,
        expires_at: datetime | None = None,
        usage_limit: int = 100,
        per_customer_limit: int = 1,
        is_active: bool = True,
    ) -> tuple[Coupon, int]:
        normalized_code = code.strip().upper()
        if len(normalized_code) < 3 or len(normalized_code) > 40:
            raise OwnerError(400, "Coupon code must be between 3 and 40 characters")
        existing = self._db.scalar(
            select(Coupon).where(Coupon.mess_id == mess.id, Coupon.code == normalized_code)
        )
        if existing is not None:
            raise OwnerError(409, f"Coupon code '{normalized_code}' already exists for this mess")
        if discount_type == DiscountType.PERCENT and discount_value > Decimal("100.00"):
            raise OwnerError(400, "Percentage discount cannot exceed 100")

        coupon = Coupon(
            mess_id=mess.id,
            code=normalized_code,
            title=title.strip(),
            discount_type=discount_type,
            discount_value=discount_value.quantize(Decimal("0.01")),
            max_discount_cap=max_discount_cap.quantize(Decimal("0.01")) if max_discount_cap is not None else None,
            min_order_value=min_order_value.quantize(Decimal("0.01")),
            applicable_categories=list(applicable_categories or []),
            starts_at=utcnow(),
            expires_at=_ensure_utc(expires_at) if expires_at else utcnow() + timedelta(days=7),
            usage_count=0,
            usage_limit=usage_limit,
            per_customer_limit=per_customer_limit,
            is_active=is_active,
        )
        self._db.add(coupon)
        self._db.flush()
        notifications_sent = 0
        if is_active:
            min_clause = f" on orders above {_format_inr(min_order_value)}." if min_order_value > 0 else "."
            notifications_sent = _notify_customers(
                self._db,
                mess_id=mess.id,
                notification_type="new_offer",
                title=f"New offer at {mess.name}: {normalized_code}",
                body=f"Use {normalized_code} to get {coupon.title}{min_clause}",
            )
        return coupon, notifications_sent

    def create_coupon(
        self,
        owner: User,
        *,
        mess_id: int,
        code: str,
        title: str,
        discount_type: DiscountType,
        discount_value: Decimal,
        min_order_value: Decimal = Decimal("0.00"),
        max_discount_cap: Decimal | None = None,
        applicable_categories: list[str] | None = None,
        expires_at: datetime | None = None,
        usage_limit: int = 100,
        per_customer_limit: int = 1,
        is_active: bool = True,
    ) -> dict[str, Any]:
        mess = _require_owned_mess(self._db, owner, mess_id)
        coupon, _ = self._create_coupon_record(
            mess=mess,
            code=code,
            title=title,
            discount_type=discount_type,
            discount_value=discount_value,
            min_order_value=min_order_value,
            max_discount_cap=max_discount_cap,
            applicable_categories=applicable_categories,
            expires_at=expires_at,
            usage_limit=usage_limit,
            per_customer_limit=per_customer_limit,
            is_active=is_active,
        )
        after = _serialize_coupon(coupon)
        _record_audit_log(
            self._db,
            actor_id=owner.id,
            mess_id=mess.id,
            action="coupon_created",
            entity_type="coupon",
            entity_id=coupon.id,
            before_state={},
            after_state=after,
        )
        self._db.commit()
        bump_discovery_cache(self._cache)
        return after

    def update_coupon(
        self,
        owner: User,
        *,
        coupon_id: int,
        title: str | None = None,
        is_active: bool | None = None,
        usage_limit: int | None = None,
        expires_at: datetime | None = None,
    ) -> dict[str, Any]:
        coupon = self._db.get(Coupon, coupon_id)
        if coupon is None:
            raise OwnerError(404, "Coupon not found")
        mess = _require_owned_mess(self._db, owner, coupon.mess_id)
        before = _serialize_coupon(coupon)
        if title is not None:
            coupon.title = title.strip()
        if is_active is not None:
            coupon.is_active = is_active
        if usage_limit is not None:
            coupon.usage_limit = usage_limit
        if expires_at is not None:
            coupon.expires_at = _ensure_utc(expires_at)
        self._db.flush()
        after = _serialize_coupon(coupon)
        _record_audit_log(
            self._db,
            actor_id=owner.id,
            mess_id=mess.id,
            action="coupon_updated",
            entity_type="coupon",
            entity_id=coupon.id,
            before_state=before,
            after_state=after,
        )
        self._db.commit()
        bump_discovery_cache(self._cache)
        return after

    # ------------------------------------------------------------------
    # Inventory (with low-stock alerts)
    # ------------------------------------------------------------------

    def list_inventory(self, owner: User, *, mess_id: int) -> dict[str, Any]:
        mess = _require_owned_mess(self._db, owner, mess_id)
        rows = self._db.scalars(
            select(InventoryItem).where(InventoryItem.mess_id == mess.id).order_by(InventoryItem.name)
        ).all()
        items = [
            {
                "id": r.id,
                "mess_id": r.mess_id,
                "name": r.name,
                "quantity": float(r.quantity),
                "unit": r.unit,
                "reorder_threshold": float(r.reorder_threshold),
                "is_low_stock": float(r.quantity) <= float(r.reorder_threshold),
                "updated_at": _ensure_utc(r.updated_at).isoformat(),
            }
            for r in rows
        ]
        return {
            "items": items,
            "low_stock_count": sum(1 for item in items if item["is_low_stock"]),
        }

    def create_inventory_item(
        self,
        owner: User,
        *,
        mess_id: int,
        name: str,
        quantity: float,
        unit: str,
        reorder_threshold: float = 0.0,
    ) -> dict[str, Any]:
        mess = _require_owned_mess(self._db, owner, mess_id)
        item = InventoryItem(
            mess_id=mess.id,
            name=name.strip(),
            quantity=quantity,
            unit=unit.strip(),
            reorder_threshold=reorder_threshold,
        )
        self._db.add(item)
        self._db.flush()
        after = {
            "id": item.id,
            "mess_id": item.mess_id,
            "name": item.name,
            "quantity": float(item.quantity),
            "unit": item.unit,
            "reorder_threshold": float(item.reorder_threshold),
            "is_low_stock": float(item.quantity) <= float(item.reorder_threshold),
            "updated_at": _ensure_utc(item.updated_at).isoformat(),
        }
        _record_audit_log(
            self._db,
            actor_id=owner.id,
            mess_id=mess.id,
            action="inventory_item_created",
            entity_type="inventory_item",
            entity_id=item.id,
            before_state={},
            after_state=after,
        )
        self._db.commit()
        self._db.refresh(item)
        after["updated_at"] = _ensure_utc(item.updated_at).isoformat()
        return after

    def update_inventory_item(
        self,
        owner: User,
        *,
        item_id: int,
        name: str | None = None,
        quantity: float | None = None,
        unit: str | None = None,
        reorder_threshold: float | None = None,
    ) -> dict[str, Any]:
        item = self._db.get(InventoryItem, item_id)
        if item is None:
            raise OwnerError(404, "Inventory item not found")
        mess = _require_owned_mess(self._db, owner, item.mess_id)
        before = {
            "id": item.id,
            "name": item.name,
            "quantity": float(item.quantity),
            "unit": item.unit,
            "reorder_threshold": float(item.reorder_threshold),
        }
        if name is not None:
            item.name = name.strip()
        if quantity is not None:
            item.quantity = quantity
        if unit is not None:
            item.unit = unit.strip()
        if reorder_threshold is not None:
            item.reorder_threshold = reorder_threshold
        self._db.flush()
        after = {
            "id": item.id,
            "mess_id": item.mess_id,
            "name": item.name,
            "quantity": float(item.quantity),
            "unit": item.unit,
            "reorder_threshold": float(item.reorder_threshold),
            "is_low_stock": float(item.quantity) <= float(item.reorder_threshold),
            "updated_at": _ensure_utc(item.updated_at).isoformat(),
        }
        _record_audit_log(
            self._db,
            actor_id=owner.id,
            mess_id=mess.id,
            action="inventory_item_updated",
            entity_type="inventory_item",
            entity_id=item.id,
            before_state=before,
            after_state=after,
        )
        self._db.commit()
        self._db.refresh(item)
        after["updated_at"] = _ensure_utc(item.updated_at).isoformat()
        return after

    def delete_inventory_item(self, owner: User, *, item_id: int) -> None:
        item = self._db.get(InventoryItem, item_id)
        if item is None:
            raise OwnerError(404, "Inventory item not found")
        mess = _require_owned_mess(self._db, owner, item.mess_id)
        before = {
            "id": item.id,
            "name": item.name,
            "quantity": float(item.quantity),
            "unit": item.unit,
            "reorder_threshold": float(item.reorder_threshold),
        }
        self._db.delete(item)
        _record_audit_log(
            self._db,
            actor_id=owner.id,
            mess_id=mess.id,
            action="inventory_item_deleted",
            entity_type="inventory_item",
            entity_id=item_id,
            before_state=before,
            after_state={},
        )
        self._db.commit()

    # ------------------------------------------------------------------
    # Daily Expenses
    # ------------------------------------------------------------------

    def list_expenses(
        self,
        owner: User,
        *,
        mess_id: int,
        days: int = 30,
    ) -> dict[str, Any]:
        mess = _require_owned_mess(self._db, owner, mess_id)
        since = date.today() - timedelta(days=max(days, 1) - 1)
        rows = self._db.scalars(
            select(DailyExpense)
            .where(DailyExpense.mess_id == mess.id, DailyExpense.expense_date >= since)
            .order_by(DailyExpense.expense_date.desc(), DailyExpense.id.desc())
        ).all()
        total = sum((r.amount for r in rows), Decimal("0.00"))
        return {
            "total_amount": float(total),
            "days": days,
            "items": [
                {
                    "id": r.id,
                    "mess_id": r.mess_id,
                    "category": r.category,
                    "amount": float(r.amount),
                    "note": r.note,
                    "expense_date": r.expense_date.isoformat(),
                    "created_at": _ensure_utc(r.created_at).isoformat(),
                }
                for r in rows
            ],
        }

    def create_expense(
        self,
        owner: User,
        *,
        mess_id: int,
        category: str,
        amount: Decimal,
        expense_date: date | None = None,
        note: str | None = None,
    ) -> dict[str, Any]:
        mess = _require_owned_mess(self._db, owner, mess_id)
        expense = DailyExpense(
            mess_id=mess.id,
            category=category.strip(),
            amount=amount.quantize(Decimal("0.01")),
            note=note.strip() if note else None,
            expense_date=expense_date or date.today(),
        )
        self._db.add(expense)
        self._db.flush()
        after = {
            "id": expense.id,
            "mess_id": expense.mess_id,
            "category": expense.category,
            "amount": float(expense.amount),
            "note": expense.note,
            "expense_date": expense.expense_date.isoformat(),
            "created_at": _ensure_utc(expense.created_at).isoformat(),
        }
        _record_audit_log(
            self._db,
            actor_id=owner.id,
            mess_id=mess.id,
            action="expense_created",
            entity_type="daily_expense",
            entity_id=expense.id,
            before_state={},
            after_state=after,
        )
        self._db.commit()
        return after

    def delete_expense(self, owner: User, *, expense_id: int) -> None:
        expense = self._db.get(DailyExpense, expense_id)
        if expense is None:
            raise OwnerError(404, "Expense record not found")
        mess = _require_owned_mess(self._db, owner, expense.mess_id)
        before = {
            "id": expense.id,
            "category": expense.category,
            "amount": float(expense.amount),
            "expense_date": expense.expense_date.isoformat(),
        }
        self._db.delete(expense)
        _record_audit_log(
            self._db,
            actor_id=owner.id,
            mess_id=mess.id,
            action="expense_deleted",
            entity_type="daily_expense",
            entity_id=expense_id,
            before_state=before,
            after_state={},
        )
        self._db.commit()

    # ------------------------------------------------------------------
    # Subscriptions, Orders & Complaints Response
    # ------------------------------------------------------------------

    def list_subscriptions(self, owner: User, *, mess_id: int) -> list[dict[str, Any]]:
        mess = _require_owned_mess(self._db, owner, mess_id)
        rows = self._db.execute(
            select(Subscription, User.full_name, Thali.name)
            .join(User, User.id == Subscription.customer_id)
            .join(Thali, Thali.id == Subscription.thali_id)
            .where(Subscription.mess_id == mess.id)
            .order_by(Subscription.created_at.desc(), Subscription.id.desc())
        ).all()
        return [
            {
                "id": sub.id,
                "customer_id": sub.customer_id,
                "customer_name": customer_name,
                "mess_id": sub.mess_id,
                "thali_id": sub.thali_id,
                "thali_name": thali_name,
                "plan_type": sub.plan_type.value,
                "status": sub.status.value,
                "start_date": sub.start_date.isoformat(),
                "end_date": sub.end_date.isoformat(),
                "price_per_cycle": float(sub.price_per_cycle),
                "created_at": _ensure_utc(sub.created_at).isoformat(),
            }
            for sub, customer_name, thali_name in rows
        ]

    def list_orders(self, owner: User, *, mess_id: int, limit: int = 50) -> list[dict[str, Any]]:
        mess = _require_owned_mess(self._db, owner, mess_id)
        rows = self._db.execute(
            select(Order, User.full_name, Thali.name)
            .join(User, User.id == Order.customer_id)
            .join(Thali, Thali.id == Order.thali_id)
            .where(Order.mess_id == mess.id)
            .order_by(Order.created_at.desc(), Order.id.desc())
            .limit(min(max(limit, 1), 200))
        ).all()
        return [
            {
                "id": order.id,
                "customer_id": order.customer_id,
                "customer_name": customer_name,
                "mess_id": order.mess_id,
                "thali_id": order.thali_id,
                "thali_name": thali_name,
                "original_price": float(order.original_price),
                "discount_amount": float(order.discount_amount),
                "final_price": float(order.final_price),
                "status": order.status.value,
                "payment_status": order.payment_status.value,
                "created_at": _ensure_utc(order.created_at).isoformat(),
            }
            for order, customer_name, thali_name in rows
        ]

    def list_complaints(self, owner: User, *, mess_id: int | None = None) -> list[dict[str, Any]]:
        if mess_id is not None:
            _require_owned_mess(self._db, owner, mess_id)
            mess_ids = [mess_id]
        else:
            mess_ids = self._owned_mess_ids(owner)
        if not mess_ids:
            return []
        rows = self._db.execute(
            select(Complaint, User.full_name, Mess.name)
            .join(User, User.id == Complaint.customer_id)
            .join(Mess, Mess.id == Complaint.mess_id)
            .where(Complaint.mess_id.in_(mess_ids))
            .order_by(Complaint.created_at.desc(), Complaint.id.desc())
        ).all()
        return [
            {
                "id": c.id,
                "customer_id": c.customer_id,
                "customer_name": customer_name,
                "mess_id": c.mess_id,
                "mess_name": mess_name,
                "category": c.category,
                "description": c.description,
                "status": c.status.value,
                "owner_response": c.owner_response,
                "admin_notes": c.admin_notes,
                "created_at": _ensure_utc(c.created_at).isoformat(),
                "resolved_at": _ensure_utc(c.resolved_at).isoformat() if c.resolved_at else None,
            }
            for c, customer_name, mess_name in rows
        ]

    def respond_to_complaint(
        self,
        owner: User,
        *,
        complaint_id: int,
        owner_response: str,
        status: ComplaintStatus | None = None,
    ) -> dict[str, Any]:
        complaint = self._db.get(Complaint, complaint_id)
        if complaint is None:
            raise OwnerError(404, "Complaint not found")
        mess = _require_owned_mess(self._db, owner, complaint.mess_id)
        cleaned = owner_response.strip()
        if not cleaned:
            raise OwnerError(400, "Owner response cannot be empty")
        before = {"status": complaint.status.value, "owner_response": complaint.owner_response}
        complaint.owner_response = cleaned
        if status is not None:
            complaint.status = status
            if status in {ComplaintStatus.RESOLVED, ComplaintStatus.DISMISSED}:
                complaint.resolved_at = utcnow()
        elif complaint.status == ComplaintStatus.OPEN:
            complaint.status = ComplaintStatus.INVESTIGATING

        after = {"status": complaint.status.value, "owner_response": complaint.owner_response}
        self._db.add(
            Notification(
                user_id=complaint.customer_id,
                notification_type="complaint_update",
                title=f"Response from {mess.name}",
                body=cleaned,
                is_read=False,
            )
        )
        _record_audit_log(
            self._db,
            actor_id=owner.id,
            mess_id=mess.id,
            action="complaint_responded",
            entity_type="complaint",
            entity_id=complaint.id,
            before_state=before,
            after_state=after,
        )
        self._db.commit()
        self._db.refresh(complaint)
        customer = self._db.get(User, complaint.customer_id)
        return {
            "id": complaint.id,
            "customer_id": complaint.customer_id,
            "customer_name": customer.full_name if customer else "",
            "mess_id": complaint.mess_id,
            "mess_name": mess.name,
            "category": complaint.category,
            "description": complaint.description,
            "status": complaint.status.value,
            "owner_response": complaint.owner_response,
            "admin_notes": complaint.admin_notes,
            "created_at": _ensure_utc(complaint.created_at).isoformat(),
            "resolved_at": _ensure_utc(complaint.resolved_at).isoformat() if complaint.resolved_at else None,
        }

    # ------------------------------------------------------------------
    # Audit Log Viewer (immutable read-only)
    # ------------------------------------------------------------------

    def list_audit_logs(
        self,
        owner: User,
        *,
        mess_id: int | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        if mess_id is not None:
            _require_owned_mess(self._db, owner, mess_id)
            mess_ids = [mess_id]
        else:
            mess_ids = self._owned_mess_ids(owner)
        if not mess_ids:
            return []
        rows = self._db.execute(
            select(AuditLog, User.full_name, Mess.name)
            .join(User, User.id == AuditLog.actor_id)
            .outerjoin(Mess, Mess.id == AuditLog.mess_id)
            .where(AuditLog.mess_id.in_(mess_ids))
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .limit(min(max(limit, 1), 250))
        ).all()
        return [
            _serialize_audit_log(log, actor_name=actor_name, mess_name=mess_name)
            for log, actor_name, mess_name in rows
        ]

    # ------------------------------------------------------------------
    # DB-computed Owner Analytics (for Recharts dashboard)
    # ------------------------------------------------------------------

    def get_analytics(self, owner: User, *, mess_id: int | None = None) -> dict[str, Any]:
        if mess_id is not None:
            mess = _require_owned_mess(self._db, owner, mess_id)
            mess_ids = [mess.id]
            scope_name = mess.name
        else:
            messes = self._db.scalars(select(Mess).where(Mess.owner_id == owner.id)).all()
            mess_ids = [m.id for m in messes]
            scope_name = messes[0].name if len(messes) == 1 else "All Managed Messes"

        now = utcnow()
        today = now.date()
        week_start_date = today - timedelta(days=6)
        month_start_date = today - timedelta(days=29)
        week_start = datetime.combine(week_start_date, time.min, tzinfo=timezone.utc)
        month_start = datetime.combine(month_start_date, time.min, tzinfo=timezone.utc)
        series_start_date = today - timedelta(days=13)

        if not mess_ids:
            return {
                "mess_id": mess_id,
                "scope_name": scope_name,
                "today_revenue": 0.0,
                "weekly_revenue": 0.0,
                "monthly_revenue": 0.0,
                "total_orders": 0,
                "completed_orders": 0,
                "cancelled_orders": 0,
                "most_ordered_thali": None,
                "least_ordered_thali": None,
                "thali_breakdown": [],
                "coupon_redemptions_count": 0,
                "coupon_discount_total": 0.0,
                "average_rating": 0.0,
                "review_count": 0,
                "rating_axes": {"taste": 0.0, "hygiene": 0.0, "quantity": 0.0, "affordability": 0.0},
                "active_subscriptions_count": 0,
                "subscription_revenue_estimate": 0.0,
                "total_complaints": 0,
                "open_complaints": 0,
                "resolved_complaints": 0,
                "total_expenses_30d": 0.0,
                "net_estimated_margin_30d": 0.0,
                "low_stock_count": 0,
                "pending_proposals_count": 0,
                "daily_revenue_series": [
                    {
                        "date": (series_start_date + timedelta(days=i)).isoformat(),
                        "label": (series_start_date + timedelta(days=i)).strftime("%d %b"),
                        "revenue": 0.0,
                        "orders": 0,
                        "expenses": 0.0,
                    }
                    for i in range(14)
                ],
                "complaint_status_series": [],
            }

        orders = self._db.scalars(select(Order).where(Order.mess_id.in_(mess_ids))).all()
        valid_orders = [o for o in orders if o.status != OrderStatus.CANCELLED]
        completed_orders = sum(1 for o in orders if o.status == OrderStatus.COMPLETED)
        cancelled_orders = sum(1 for o in orders if o.status == OrderStatus.CANCELLED)

        today_revenue = Decimal("0.00")
        weekly_revenue = Decimal("0.00")
        monthly_revenue = Decimal("0.00")
        daily_rev_map: dict[date, Decimal] = defaultdict(lambda: Decimal("0.00"))
        daily_ord_map: dict[date, int] = defaultdict(int)
        thali_order_counts: dict[int, int] = defaultdict(int)
        thali_revenue: dict[int, Decimal] = defaultdict(lambda: Decimal("0.00"))

        for o in valid_orders:
            created = _ensure_utc(o.created_at)
            order_date = created.date()
            if order_date == today:
                today_revenue += o.final_price
            if created >= week_start:
                weekly_revenue += o.final_price
            if created >= month_start:
                monthly_revenue += o.final_price
            if order_date >= series_start_date:
                daily_rev_map[order_date] += o.final_price
                daily_ord_map[order_date] += 1
            thali_order_counts[o.thali_id] += 1
            thali_revenue[o.thali_id] += o.final_price

        thalis = self._db.scalars(select(Thali).where(Thali.mess_id.in_(mess_ids)).order_by(Thali.id)).all()
        thali_breakdown = [
            {
                "thali_id": t.id,
                "name": t.name,
                "order_count": thali_order_counts.get(t.id, 0),
                "revenue": float(thali_revenue.get(t.id, Decimal("0.00"))),
                "original_price": float(t.original_price),
                "is_available": t.is_available,
            }
            for t in thalis
        ]
        thali_breakdown.sort(key=lambda x: (-x["order_count"], -x["revenue"], x["name"]))
        most_ordered = thali_breakdown[0] if thali_breakdown and thali_breakdown[0]["order_count"] > 0 else None
        least_ordered = (
            min(thali_breakdown, key=lambda x: (x["order_count"], x["revenue"], x["name"]))
            if thali_breakdown and len(thali_breakdown) > 1
            else (thali_breakdown[0] if thali_breakdown else None)
        )

        # Coupons
        coupon_ids = list(
            self._db.scalars(select(Coupon.id).where(Coupon.mess_id.in_(mess_ids))).all()
        )
        redemption_count = 0
        redemption_discount = Decimal("0.00")
        if coupon_ids:
            row = self._db.execute(
                select(func.count(CouponRedemption.id), func.coalesce(func.sum(CouponRedemption.discount_amount), 0)).where(
                    CouponRedemption.coupon_id.in_(coupon_ids)
                )
            ).one()
            redemption_count = int(row[0] or 0)
            redemption_discount = Decimal(str(row[1] or 0)).quantize(Decimal("0.01"))

        # Verified Reviews
        reviews = self._db.scalars(
            select(VerifiedReview).where(VerifiedReview.mess_id.in_(mess_ids))
        ).all()
        review_count = len(reviews)
        if review_count > 0:
            avg_rating = round(sum(r.overall for r in reviews) / review_count, 2)
            rating_axes = {
                "taste": round(sum(r.taste for r in reviews) / review_count, 2),
                "hygiene": round(sum(r.hygiene for r in reviews) / review_count, 2),
                "quantity": round(sum(r.quantity for r in reviews) / review_count, 2),
                "affordability": round(sum(r.affordability for r in reviews) / review_count, 2),
            }
        else:
            avg_rating = 0.0
            rating_axes = {"taste": 0.0, "hygiene": 0.0, "quantity": 0.0, "affordability": 0.0}

        # Active Subscriptions
        active_subs = self._db.scalars(
            select(Subscription).where(
                Subscription.mess_id.in_(mess_ids),
                Subscription.status == SubscriptionStatus.ACTIVE,
            )
        ).all()
        sub_rev = sum((s.price_per_cycle for s in active_subs), Decimal("0.00"))

        # Complaints
        complaints = self._db.scalars(select(Complaint).where(Complaint.mess_id.in_(mess_ids))).all()
        complaint_counts: dict[str, int] = defaultdict(int)
        for c in complaints:
            complaint_counts[c.status.value] += 1
        open_complaints = complaint_counts.get("open", 0) + complaint_counts.get("investigating", 0)
        resolved_complaints = complaint_counts.get("resolved", 0) + complaint_counts.get("dismissed", 0)

        # Expenses (30d + daily series)
        expense_rows = self._db.scalars(
            select(DailyExpense).where(
                DailyExpense.mess_id.in_(mess_ids),
                DailyExpense.expense_date >= (today - timedelta(days=29)),
            )
        ).all()
        total_expenses_30d = sum((e.amount for e in expense_rows), Decimal("0.00"))
        daily_exp_map: dict[date, Decimal] = defaultdict(lambda: Decimal("0.00"))
        for e in expense_rows:
            if e.expense_date >= series_start_date:
                daily_exp_map[e.expense_date] += e.amount

        # Inventory & Proposals
        low_stock_count = int(
            self._db.scalar(
                select(func.count(InventoryItem.id)).where(
                    InventoryItem.mess_id.in_(mess_ids),
                    InventoryItem.quantity <= InventoryItem.reorder_threshold,
                )
            )
            or 0
        )
        pending_proposals_count = int(
            self._db.scalar(
                select(func.count(PendingChangeProposal.id)).where(
                    PendingChangeProposal.mess_id.in_(mess_ids),
                    PendingChangeProposal.status == ProposalStatus.PENDING,
                )
            )
            or 0
        )

        daily_series = []
        for i in range(14):
            d = series_start_date + timedelta(days=i)
            daily_series.append(
                {
                    "date": d.isoformat(),
                    "label": d.strftime("%d %b"),
                    "revenue": float(daily_rev_map.get(d, Decimal("0.00"))),
                    "orders": int(daily_ord_map.get(d, 0)),
                    "expenses": float(daily_exp_map.get(d, Decimal("0.00"))),
                }
            )

        complaint_status_series = [
            {"status": status_name, "count": complaint_counts.get(status_name, 0)}
            for status_name in ("open", "investigating", "resolved", "dismissed")
        ]

        return {
            "mess_id": mess_id,
            "scope_name": scope_name,
            "today_revenue": float(today_revenue),
            "weekly_revenue": float(weekly_revenue),
            "monthly_revenue": float(monthly_revenue),
            "total_orders": len(valid_orders),
            "completed_orders": completed_orders,
            "cancelled_orders": cancelled_orders,
            "most_ordered_thali": most_ordered,
            "least_ordered_thali": least_ordered,
            "thali_breakdown": thali_breakdown,
            "coupon_redemptions_count": redemption_count,
            "coupon_discount_total": float(redemption_discount),
            "average_rating": avg_rating,
            "review_count": review_count,
            "rating_axes": rating_axes,
            "active_subscriptions_count": len(active_subs),
            "subscription_revenue_estimate": float(sub_rev),
            "total_complaints": len(complaints),
            "open_complaints": open_complaints,
            "resolved_complaints": resolved_complaints,
            "total_expenses_30d": float(total_expenses_30d),
            "net_estimated_margin_30d": float(monthly_revenue - total_expenses_30d),
            "low_stock_count": low_stock_count,
            "pending_proposals_count": pending_proposals_count,
            "daily_revenue_series": daily_series,
            "complaint_status_series": complaint_status_series,
        }
