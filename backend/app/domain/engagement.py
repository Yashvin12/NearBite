"""Customer trust and engagement domain module (ADR-0002, ADR-0005).

Handles server-validated Orders, Repeat Orders, Subscriptions, Mess-bound QR
Verified Visits, strictly gated Verified Reviews, Favourites, Notifications,
and Complaints.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import hmac
import secrets
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import utcnow
from app.db.models import (
    Complaint,
    ComplaintStatus,
    Coupon,
    CouponRedemption,
    Favourite,
    Mess,
    Notification,
    Order,
    OrderStatus,
    PaymentStatus,
    Subscription,
    SubscriptionPlan,
    SubscriptionStatus,
    Thali,
    User,
    UserRole,
    VerifiedReview,
    VerifiedVisit,
)
from app.domain.discovery import bump_discovery_cache, derive_mess_categories
from app.domain.ports import CachePort
from app.domain.pricing import (
    CouponSpec,
    PriceBreakdown,
    PricingEngine,
    coupon_spec_from_model,
)

QR_TOKEN_TTL_SECONDS = 900  # 15 minutes
SUBSCRIPTION_CYCLE_DAYS: dict[SubscriptionPlan, int] = {
    SubscriptionPlan.WEEKLY: 7,
    SubscriptionPlan.MONTHLY: 30,
}
ALLOWED_COMPLAINT_CATEGORIES: tuple[str, ...] = (
    "hygiene",
    "pricing",
    "quantity",
    "quality",
    "service",
    "other",
)


class EngagementError(Exception):
    """Domain error mapped cleanly to an HTTP status code and detail string."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@dataclass(frozen=True)
class QrTokenResult:
    token: str
    mess_id: int
    mess_slug: str
    mess_name: str
    expires_at: datetime
    expires_in_seconds: int


@dataclass(frozen=True)
class ReviewEligibility:
    can_review: bool
    already_reviewed: bool
    has_completed_order: bool
    has_verified_visit: bool
    verified_via: str | None
    reason: str | None


@dataclass(frozen=True)
class MessReviewsResult:
    mess_id: int
    mess_slug: str
    overall: float
    review_count: int
    taste: float
    hygiene: float
    quantity: float
    affordability: float
    reviews: list[dict[str, Any]]


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _format_inr(amount: Decimal) -> str:
    quantized = amount.quantize(Decimal("0.01"))
    if quantized == quantized.to_integral_value():
        return f"₹{int(quantized)}"
    return f"₹{quantized}"


def _qr_signing_key(mess: Mess, settings: Settings) -> bytes:
    return f"{settings.jwt_secret_key}:{mess.qr_token_secret}".encode("utf-8")


def _compute_qr_signature(mess: Mess, settings: Settings, payload: str) -> str:
    return hmac.new(
        _qr_signing_key(mess, settings),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _hash_qr_token(token: str, settings: Settings) -> str:
    return hmac.new(
        settings.jwt_secret_key.encode("utf-8"),
        token.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


class EngagementService:
    """Authoritative service for customer trust & engagement workflows."""

    def __init__(
        self,
        db: Session,
        settings: Settings,
        *,
        pricing_engine: PricingEngine | None = None,
        cache: CachePort | None = None,
    ) -> None:
        self._db = db
        self._settings = settings
        self._pricing = pricing_engine or PricingEngine()
        self._cache = cache

    # ------------------------------------------------------------------
    # Shared lookups
    # ------------------------------------------------------------------

    def _resolve_mess(self, identifier: str | int) -> Mess:
        if isinstance(identifier, int):
            mess = self._db.get(Mess, identifier)
        else:
            cleaned = identifier.strip()
            mess = (
                self._db.get(Mess, int(cleaned))
                if cleaned.isdigit()
                else self._db.scalar(select(Mess).where(Mess.slug == cleaned))
            )
        if mess is None:
            raise EngagementError(404, "Mess not found")
        return mess

    def _resolve_thali(self, mess: Mess, thali_id: int | None) -> Thali:
        if thali_id is not None:
            thali = self._db.scalar(
                select(Thali).where(Thali.id == thali_id, Thali.mess_id == mess.id)
            )
            if thali is None:
                raise EngagementError(404, "Thali not found for this mess")
        else:
            thali = self._db.scalar(
                select(Thali)
                .where(Thali.mess_id == mess.id, Thali.is_available.is_(True))
                .order_by(Thali.is_signature.desc(), Thali.id.asc())
            )
            if thali is None:
                raise EngagementError(400, "No available Thali found for this mess")
        if not thali.is_available:
            raise EngagementError(400, "Selected Thali is currently unavailable")
        return thali

    def _load_mess_coupons(self, mess_id: int) -> tuple[dict[int, Coupon], list[CouponSpec]]:
        models = self._db.scalars(select(Coupon).where(Coupon.mess_id == mess_id)).all()
        by_id = {c.id: c for c in models}
        specs = [coupon_spec_from_model(c) for c in models]
        return by_id, specs

    def _load_customer_redemptions(self, customer_id: int, coupon_ids: Sequence[int]) -> dict[int, int]:
        if not coupon_ids:
            return {}
        rows = self._db.execute(
            select(CouponRedemption.coupon_id, func.count(CouponRedemption.id))
            .where(
                CouponRedemption.user_id == customer_id,
                CouponRedemption.coupon_id.in_(coupon_ids),
            )
            .group_by(CouponRedemption.coupon_id)
        ).all()
        return {int(cid): int(cnt) for cid, cnt in rows}

    def _evaluate_pricing(
        self,
        *,
        mess: Mess,
        thali: Thali,
        customer_id: int,
        coupon_code: str | None,
        now: datetime,
    ) -> tuple[PriceBreakdown, dict[int, Coupon]]:
        coupons_by_id, coupon_specs = self._load_mess_coupons(mess.id)
        redemptions = self._load_customer_redemptions(customer_id, list(coupons_by_id.keys()))
        categories = derive_mess_categories(mess, thali.dietary_preference)

        if coupon_code is not None and coupon_code.strip():
            normalized = coupon_code.strip().upper()
            target_specs = [c for c in coupon_specs if c.code.upper() == normalized]
            if not target_specs:
                raise EngagementError(400, f"Coupon {normalized} not found for this mess")
            breakdown = self._pricing.evaluate(
                original_price=Decimal(str(thali.original_price)),
                dietary_preference=thali.dietary_preference,
                item_categories=categories,
                coupons=target_specs,
                customer_redemption_by_coupon_id=redemptions,
                now=now,
            )
            if breakdown.applied_coupon is None:
                reason = (
                    breakdown.rejected_coupons[0].reason
                    if breakdown.rejected_coupons
                    else "Coupon is not eligible for this order"
                )
                raise EngagementError(400, f"Coupon {normalized} cannot be applied: {reason}")
            return breakdown, coupons_by_id

        breakdown = self._pricing.evaluate(
            original_price=Decimal(str(thali.original_price)),
            dietary_preference=thali.dietary_preference,
            item_categories=categories,
            coupons=coupon_specs,
            customer_redemption_by_coupon_id=redemptions,
            now=now,
        )
        return breakdown, coupons_by_id

    def _assert_mess_manager(self, actor: User, mess: Mess) -> None:
        if actor.role == UserRole.ADMIN:
            return
        if actor.role == UserRole.OWNER and mess.owner_id == actor.id:
            return
        raise EngagementError(403, "Only the owning Mess Owner or Regional Admin can perform this action")

    def _serialize_order(self, order: Order) -> dict[str, Any]:
        mess = self._db.get(Mess, order.mess_id)
        thali = self._db.get(Thali, order.thali_id)
        coupon = self._db.get(Coupon, order.coupon_id) if order.coupon_id is not None else None
        return {
            "id": order.id,
            "customer_id": order.customer_id,
            "mess_id": order.mess_id,
            "mess_slug": mess.slug if mess else "",
            "mess_name": mess.name if mess else "",
            "thali_id": order.thali_id,
            "thali_name": thali.name if thali else "",
            "coupon_code": coupon.code if coupon else None,
            "original_price": float(order.original_price),
            "discount_amount": float(order.discount_amount),
            "fee_amount": float(order.fee_amount),
            "final_price": float(order.final_price),
            "status": order.status.value,
            "payment_status": order.payment_status.value,
            "created_at": order.created_at,
        }

    def _serialize_subscription(self, sub: Subscription) -> dict[str, Any]:
        mess = self._db.get(Mess, sub.mess_id)
        thali = self._db.get(Thali, sub.thali_id)
        return {
            "id": sub.id,
            "customer_id": sub.customer_id,
            "mess_id": sub.mess_id,
            "mess_slug": mess.slug if mess else "",
            "mess_name": mess.name if mess else "",
            "thali_id": sub.thali_id,
            "thali_name": thali.name if thali else "",
            "plan_type": sub.plan_type.value,
            "status": sub.status.value,
            "start_date": sub.start_date,
            "end_date": sub.end_date,
            "price_per_cycle": float(sub.price_per_cycle),
            "created_at": sub.created_at,
        }

    def _add_notification(
        self,
        *,
        user_id: int,
        notification_type: str,
        title: str,
        body: str,
    ) -> Notification:
        notif = Notification(
            user_id=user_id,
            notification_type=notification_type,
            title=title[:160],
            body=body,
            is_read=False,
        )
        self._db.add(notif)
        return notif

    # ------------------------------------------------------------------
    # Orders & Repeat Orders
    # ------------------------------------------------------------------

    def place_order(
        self,
        customer: User,
        *,
        mess_identifier: str | int,
        thali_id: int | None = None,
        coupon_code: str | None = None,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        current_time = _ensure_utc(now or utcnow())
        mess = self._resolve_mess(mess_identifier)
        thali = self._resolve_thali(mess, thali_id)
        breakdown, _ = self._evaluate_pricing(
            mess=mess,
            thali=thali,
            customer_id=customer.id,
            coupon_code=coupon_code,
            now=current_time,
        )

        applied_coupon_id: int | None = None
        if breakdown.applied_coupon is not None and breakdown.applied_coupon.coupon_id is not None:
            applied_coupon_id = breakdown.applied_coupon.coupon_id
            # Atomic usage increment prevents race-condition over-redemption.
            result = self._db.execute(
                update(Coupon)
                .where(
                    Coupon.id == applied_coupon_id,
                    Coupon.is_active.is_(True),
                    Coupon.usage_count < Coupon.usage_limit,
                )
                .values(usage_count=Coupon.usage_count + 1)
            )
            if result.rowcount != 1:
                self._db.rollback()
                raise EngagementError(409, "Coupon usage limit has been reached; please retry")

        order = Order(
            customer_id=customer.id,
            mess_id=mess.id,
            thali_id=thali.id,
            coupon_id=applied_coupon_id,
            original_price=breakdown.original_price,
            discount_amount=breakdown.discount_amount,
            fee_amount=breakdown.fee_amount,
            final_price=breakdown.final_price,
            status=OrderStatus.CONFIRMED,
            payment_status=PaymentStatus.PENDING,
        )
        self._db.add(order)
        self._db.flush()

        if applied_coupon_id is not None:
            redemption = CouponRedemption(
                coupon_id=applied_coupon_id,
                user_id=customer.id,
                order_id=order.id,
                discount_amount=breakdown.discount_amount,
                redeemed_at=current_time,
            )
            self._db.add(redemption)
            self._db.flush()
            applied_spec = breakdown.applied_coupon
            if applied_spec is not None and applied_spec.per_customer_limit > 0:
                used_count = (
                    self._db.scalar(
                        select(func.count(CouponRedemption.id)).where(
                            CouponRedemption.coupon_id == applied_coupon_id,
                            CouponRedemption.user_id == customer.id,
                        )
                    )
                    or 0
                )
                if used_count > applied_spec.per_customer_limit:
                    self._db.rollback()
                    raise EngagementError(
                        400,
                        f"Coupon {applied_spec.code} cannot be applied: Per-customer limit reached",
                    )

        coupon_note = ""
        if breakdown.applied_coupon is not None and breakdown.discount_amount > Decimal("0.00"):
            coupon_note = (
                f" Saved {_format_inr(breakdown.discount_amount)} with {breakdown.applied_coupon.code}."
            )
        self._add_notification(
            user_id=customer.id,
            notification_type="order_confirmed",
            title=f"Order confirmed at {mess.name}",
            body=(
                f"{thali.name} ordered for {_format_inr(breakdown.final_price)}.{coupon_note}"
            ),
        )

        self._db.commit()
        self._db.refresh(order)
        bump_discovery_cache(self._cache)
        return self._serialize_order(order)

    def repeat_order(
        self,
        customer: User,
        *,
        order_id: int,
        coupon_code: str | None = None,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        previous = self._db.get(Order, order_id)
        if previous is None:
            raise EngagementError(404, "Previous order not found")
        if previous.customer_id != customer.id:
            raise EngagementError(403, "You can only repeat your own orders")

        return self.place_order(
            customer,
            mess_identifier=previous.mess_id,
            thali_id=previous.thali_id,
            coupon_code=coupon_code,
            now=now,
        )

    def list_orders(self, customer: User) -> list[dict[str, Any]]:
        orders = self._db.scalars(
            select(Order)
            .where(Order.customer_id == customer.id)
            .order_by(Order.created_at.desc(), Order.id.desc())
        ).all()
        return [self._serialize_order(o) for o in orders]

    def get_order(self, customer: User, order_id: int) -> dict[str, Any]:
        order = self._db.get(Order, order_id)
        if order is None:
            raise EngagementError(404, "Order not found")
        if order.customer_id != customer.id:
            raise EngagementError(403, "You can only view your own orders")
        return self._serialize_order(order)

    def cancel_order(self, customer: User, order_id: int) -> dict[str, Any]:
        order = self._db.get(Order, order_id)
        if order is None:
            raise EngagementError(404, "Order not found")
        if order.customer_id != customer.id:
            raise EngagementError(403, "You can only cancel your own orders")
        if order.status not in {OrderStatus.CONFIRMED, OrderStatus.PREPARING}:
            raise EngagementError(409, f"Cannot cancel order in {order.status.value} status")
        order.status = OrderStatus.CANCELLED
        self._db.commit()
        self._db.refresh(order)
        bump_discovery_cache(self._cache)
        return self._serialize_order(order)

    def complete_order(self, actor: User, order_id: int) -> dict[str, Any]:
        order = self._db.get(Order, order_id)
        if order is None:
            raise EngagementError(404, "Order not found")
        mess = self._db.get(Mess, order.mess_id)
        if mess is None:
            raise EngagementError(404, "Mess not found")
        self._assert_mess_manager(actor, mess)
        if order.status == OrderStatus.CANCELLED:
            raise EngagementError(409, "Cancelled orders cannot be marked completed")
        order.status = OrderStatus.COMPLETED
        order.payment_status = PaymentStatus.PAID
        self._add_notification(
            user_id=order.customer_id,
            notification_type="order_completed",
            title=f"Order completed at {mess.name}",
            body="Your meal order is complete. You can now submit a Verified Review!",
        )
        self._db.commit()
        self._db.refresh(order)
        bump_discovery_cache(self._cache)
        return self._serialize_order(order)

    # ------------------------------------------------------------------
    # Subscriptions
    # ------------------------------------------------------------------

    def create_subscription(
        self,
        customer: User,
        *,
        mess_identifier: str | int,
        thali_id: int | None = None,
        plan_type: SubscriptionPlan,
        start_date: date | None = None,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        current_time = _ensure_utc(now or utcnow())
        mess = self._resolve_mess(mess_identifier)
        thali = self._resolve_thali(mess, thali_id)

        cycle_days = SUBSCRIPTION_CYCLE_DAYS[plan_type]
        effective_start = start_date or current_time.date()
        effective_end = effective_start + timedelta(days=cycle_days - 1)

        # Subscriptions are billed on the authoritative Thali Original Price per cycle.
        # Single-order coupons are never silently multiplied across 7/30 days.
        daily_price = Decimal(str(thali.original_price)).quantize(Decimal("0.01"))
        price_per_cycle = (daily_price * Decimal(cycle_days)).quantize(Decimal("0.01"))

        sub = Subscription(
            customer_id=customer.id,
            mess_id=mess.id,
            thali_id=thali.id,
            plan_type=plan_type,
            status=SubscriptionStatus.ACTIVE,
            start_date=effective_start,
            end_date=effective_end,
            price_per_cycle=price_per_cycle,
        )
        self._db.add(sub)
        self._add_notification(
            user_id=customer.id,
            notification_type="subscription_active",
            title=f"{plan_type.value.capitalize()} Subscription started",
            body=(
                f"{thali.name} at {mess.name} ({effective_start.isoformat()} to "
                f"{effective_end.isoformat()}) for {_format_inr(price_per_cycle)}."
            ),
        )
        self._db.commit()
        self._db.refresh(sub)
        return self._serialize_subscription(sub)

    def list_subscriptions(self, customer: User) -> list[dict[str, Any]]:
        subs = self._db.scalars(
            select(Subscription)
            .where(Subscription.customer_id == customer.id)
            .order_by(Subscription.created_at.desc(), Subscription.id.desc())
        ).all()
        return [self._serialize_subscription(s) for s in subs]

    def cancel_subscription(self, customer: User, subscription_id: int) -> dict[str, Any]:
        sub = self._db.get(Subscription, subscription_id)
        if sub is None:
            raise EngagementError(404, "Subscription not found")
        if sub.customer_id != customer.id:
            raise EngagementError(403, "You can only cancel your own subscriptions")
        if sub.status == SubscriptionStatus.CANCELLED:
            raise EngagementError(409, "Subscription is already cancelled")
        sub.status = SubscriptionStatus.CANCELLED
        self._db.commit()
        self._db.refresh(sub)
        return self._serialize_subscription(sub)

    # ------------------------------------------------------------------
    # QR Verified Visits
    # ------------------------------------------------------------------

    def issue_qr_token(
        self,
        actor: User,
        *,
        mess_identifier: str | int,
        now: datetime | None = None,
    ) -> QrTokenResult:
        mess = self._resolve_mess(mess_identifier)
        self._assert_mess_manager(actor, mess)

        current_time = _ensure_utc(now or utcnow())
        expires_at = current_time + timedelta(seconds=QR_TOKEN_TTL_SECONDS)
        exp_ts = int(expires_at.timestamp())
        nonce = secrets.token_hex(6)
        payload = f"{mess.id}.{exp_ts}.{nonce}"
        signature = _compute_qr_signature(mess, self._settings, payload)
        token = f"{payload}.{signature}"

        return QrTokenResult(
            token=token,
            mess_id=mess.id,
            mess_slug=mess.slug,
            mess_name=mess.name,
            expires_at=expires_at,
            expires_in_seconds=QR_TOKEN_TTL_SECONDS,
        )

    def verify_qr_visit(
        self,
        customer: User,
        *,
        mess_identifier: str | int,
        token: str,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        current_time = _ensure_utc(now or utcnow())
        mess = self._resolve_mess(mess_identifier)
        raw_token = token.strip()
        parts = raw_token.split(".")
        if len(parts) != 4:
            raise EngagementError(400, "Invalid QR token format")

        token_mess_str, exp_str, nonce, provided_sig = parts
        if not (token_mess_str.isdigit() and exp_str.isdigit() and nonce):
            raise EngagementError(400, "Invalid QR token payload")

        token_mess_id = int(token_mess_str)
        if token_mess_id != mess.id:
            raise EngagementError(403, "This QR token is not bound to the selected mess")

        payload = f"{token_mess_str}.{exp_str}.{nonce}"
        expected_sig = _compute_qr_signature(mess, self._settings, payload)
        if not hmac.compare_digest(provided_sig, expected_sig):
            raise EngagementError(400, "QR token signature is invalid")

        exp_ts = int(exp_str)
        if exp_ts <= int(current_time.timestamp()):
            raise EngagementError(400, "QR token has expired; please request a fresh code")

        token_hash = _hash_qr_token(raw_token, self._settings)
        existing_replay = self._db.scalar(
            select(VerifiedVisit).where(
                VerifiedVisit.customer_id == customer.id,
                VerifiedVisit.mess_id == mess.id,
                VerifiedVisit.qr_token_hash == token_hash,
            )
        )
        if existing_replay is not None:
            raise EngagementError(409, "This QR token has already been redeemed for your visit")

        visit = VerifiedVisit(
            customer_id=customer.id,
            mess_id=mess.id,
            qr_token_hash=token_hash,
            verified_at=current_time,
        )
        self._db.add(visit)
        self._add_notification(
            user_id=customer.id,
            notification_type="visit_verified",
            title=f"Visit verified at {mess.name}",
            body="Your QR check-in is recorded. You can now submit a Verified Review!",
        )
        self._db.commit()
        self._db.refresh(visit)
        bump_discovery_cache(self._cache)

        total_visits = (
            self._db.scalar(
                select(func.count(VerifiedVisit.id)).where(VerifiedVisit.mess_id == mess.id)
            )
            or 0
        )
        return {
            "id": visit.id,
            "customer_id": visit.customer_id,
            "mess_id": mess.id,
            "mess_slug": mess.slug,
            "mess_name": mess.name,
            "verified_at": visit.verified_at,
            "mess_visit_count": int(total_visits),
        }

    def list_verified_visits(self, customer: User) -> list[dict[str, Any]]:
        visits = self._db.scalars(
            select(VerifiedVisit)
            .where(VerifiedVisit.customer_id == customer.id)
            .order_by(VerifiedVisit.verified_at.desc(), VerifiedVisit.id.desc())
        ).all()
        if not visits:
            return []

        mess_ids = list({v.mess_id for v in visits})
        messes_by_id = {
            m.id: m for m in self._db.scalars(select(Mess).where(Mess.id.in_(mess_ids))).all()
        }
        visit_count_rows = self._db.execute(
            select(VerifiedVisit.mess_id, func.count(VerifiedVisit.id))
            .where(VerifiedVisit.mess_id.in_(mess_ids))
            .group_by(VerifiedVisit.mess_id)
        ).all()
        visit_counts = {int(mid): int(cnt) for mid, cnt in visit_count_rows}

        return [
            {
                "id": v.id,
                "customer_id": v.customer_id,
                "mess_id": v.mess_id,
                "mess_slug": messes_by_id[v.mess_id].slug if v.mess_id in messes_by_id else "",
                "mess_name": messes_by_id[v.mess_id].name if v.mess_id in messes_by_id else "",
                "verified_at": v.verified_at,
                "mess_visit_count": visit_counts.get(v.mess_id, 0),
            }
            for v in visits
        ]

    # ------------------------------------------------------------------
    # Verified Reviews
    # ------------------------------------------------------------------

    def _resolve_review_prerequisites(
        self, customer_id: int, mess_id: int
    ) -> tuple[VerifiedReview | None, Order | None, VerifiedVisit | None]:
        existing = self._db.scalar(
            select(VerifiedReview).where(
                VerifiedReview.customer_id == customer_id,
                VerifiedReview.mess_id == mess_id,
            )
        )
        completed_order = self._db.scalar(
            select(Order)
            .where(
                Order.customer_id == customer_id,
                Order.mess_id == mess_id,
                Order.status == OrderStatus.COMPLETED,
            )
            .order_by(Order.created_at.desc(), Order.id.desc())
        )
        verified_visit = self._db.scalar(
            select(VerifiedVisit)
            .where(
                VerifiedVisit.customer_id == customer_id,
                VerifiedVisit.mess_id == mess_id,
            )
            .order_by(VerifiedVisit.verified_at.desc(), VerifiedVisit.id.desc())
        )
        return existing, completed_order, verified_visit

    def _serialize_review(
        self,
        review: VerifiedReview,
        *,
        customer_name: str,
        mess_slug: str,
    ) -> dict[str, Any]:
        return {
            "id": review.id,
            "customer_id": review.customer_id,
            "customer_name": customer_name,
            "mess_id": review.mess_id,
            "mess_slug": mess_slug,
            "order_id": review.order_id,
            "visit_id": review.visit_id,
            "verified_via": "order" if review.order_id is not None else "visit",
            "taste": review.taste,
            "hygiene": review.hygiene,
            "quantity": review.quantity,
            "affordability": review.affordability,
            "overall": round(float(review.overall), 2),
            "comment": review.comment,
            "created_at": review.created_at,
        }

    def get_review_eligibility(
        self,
        customer: User,
        *,
        mess_identifier: str | int,
    ) -> ReviewEligibility:
        mess = self._resolve_mess(mess_identifier)
        existing, completed_order, verified_visit = self._resolve_review_prerequisites(
            customer.id, mess.id
        )
        has_order = completed_order is not None
        has_visit = verified_visit is not None
        verified_via = "order" if has_order else ("visit" if has_visit else None)

        if existing is not None:
            return ReviewEligibility(
                can_review=False,
                already_reviewed=True,
                has_completed_order=has_order,
                has_verified_visit=has_visit,
                verified_via=verified_via,
                reason="You have already submitted a verified review for this mess.",
            )
        if not has_order and not has_visit:
            return ReviewEligibility(
                can_review=False,
                already_reviewed=False,
                has_completed_order=False,
                has_verified_visit=False,
                verified_via=None,
                reason="Complete an Order or verify a Visit via QR before reviewing.",
            )
        return ReviewEligibility(
            can_review=True,
            already_reviewed=False,
            has_completed_order=has_order,
            has_verified_visit=has_visit,
            verified_via=verified_via,
            reason=None,
        )

    def submit_review(
        self,
        customer: User,
        *,
        mess_identifier: str | int,
        taste: int,
        hygiene: int,
        quantity: int,
        affordability: int,
        comment: str = "",
        now: datetime | None = None,
    ) -> dict[str, Any]:
        for axis_name, value in (
            ("taste", taste),
            ("hygiene", hygiene),
            ("quantity", quantity),
            ("affordability", affordability),
        ):
            if value < 1 or value > 5:
                raise EngagementError(400, f"{axis_name} rating must be between 1 and 5")

        mess = self._resolve_mess(mess_identifier)
        existing, completed_order, verified_visit = self._resolve_review_prerequisites(
            customer.id, mess.id
        )
        if existing is not None:
            raise EngagementError(409, "You have already submitted a verified review for this mess")
        if completed_order is None and verified_visit is None:
            raise EngagementError(
                403,
                "A completed order or verified QR visit is required before submitting a review",
            )

        overall = round((taste + hygiene + quantity + affordability) / 4.0, 2)
        review = VerifiedReview(
            customer_id=customer.id,
            mess_id=mess.id,
            order_id=completed_order.id if completed_order else None,
            visit_id=verified_visit.id if verified_visit else None,
            taste=taste,
            hygiene=hygiene,
            quantity=quantity,
            affordability=affordability,
            overall=overall,
            comment=comment.strip(),
            created_at=_ensure_utc(now or utcnow()),
        )
        self._db.add(review)
        try:
            self._db.commit()
        except IntegrityError as exc:
            self._db.rollback()
            raise EngagementError(
                409, "You have already submitted a verified review for this mess"
            ) from exc

        self._db.refresh(review)
        bump_discovery_cache(self._cache)
        return self._serialize_review(
            review, customer_name=customer.full_name, mess_slug=mess.slug
        )

    def list_mess_reviews(self, *, mess_identifier: str | int) -> MessReviewsResult:
        mess = self._resolve_mess(mess_identifier)
        rows = self._db.execute(
            select(VerifiedReview, User.full_name)
            .join(User, VerifiedReview.customer_id == User.id)
            .where(VerifiedReview.mess_id == mess.id)
            .order_by(VerifiedReview.created_at.desc(), VerifiedReview.id.desc())
        ).all()

        agg = self._db.execute(
            select(
                func.count(VerifiedReview.id),
                func.avg(VerifiedReview.overall),
                func.avg(VerifiedReview.taste),
                func.avg(VerifiedReview.hygiene),
                func.avg(VerifiedReview.quantity),
                func.avg(VerifiedReview.affordability),
            ).where(VerifiedReview.mess_id == mess.id)
        ).one()

        cnt, overall, taste, hygiene, quantity, affordability = agg
        reviews = [
            self._serialize_review(rev, customer_name=full_name, mess_slug=mess.slug)
            for rev, full_name in rows
        ]

        return MessReviewsResult(
            mess_id=mess.id,
            mess_slug=mess.slug,
            overall=round(float(overall or 0.0), 2),
            review_count=int(cnt or 0),
            taste=round(float(taste or 0.0), 2),
            hygiene=round(float(hygiene or 0.0), 2),
            quantity=round(float(quantity or 0.0), 2),
            affordability=round(float(affordability or 0.0), 2),
            reviews=reviews,
        )

    # ------------------------------------------------------------------
    # Favourites
    # ------------------------------------------------------------------

    def toggle_favourite(self, customer: User, *, mess_identifier: str | int) -> dict[str, Any]:
        mess = self._resolve_mess(mess_identifier)
        existing = self._db.scalar(
            select(Favourite).where(
                Favourite.customer_id == customer.id,
                Favourite.mess_id == mess.id,
            )
        )
        if existing is not None:
            self._db.delete(existing)
            self._db.commit()
            return {"mess_id": mess.id, "mess_slug": mess.slug, "is_favourite": False}

        self._db.add(Favourite(customer_id=customer.id, mess_id=mess.id))
        self._db.commit()
        return {"mess_id": mess.id, "mess_slug": mess.slug, "is_favourite": True}

    def remove_favourite(self, customer: User, *, mess_identifier: str | int) -> dict[str, Any]:
        mess = self._resolve_mess(mess_identifier)
        existing = self._db.scalar(
            select(Favourite).where(
                Favourite.customer_id == customer.id,
                Favourite.mess_id == mess.id,
            )
        )
        if existing is not None:
            self._db.delete(existing)
            self._db.commit()
        return {"mess_id": mess.id, "mess_slug": mess.slug, "is_favourite": False}

    def list_favourites(self, customer: User) -> list[dict[str, Any]]:
        rows = self._db.execute(
            select(Favourite, Mess)
            .join(Mess, Favourite.mess_id == Mess.id)
            .where(Favourite.customer_id == customer.id)
            .order_by(Favourite.created_at.desc(), Favourite.id.desc())
        ).all()
        return [
            {
                "mess_id": mess.id,
                "mess_slug": mess.slug,
                "mess_name": mess.name,
                "locality": mess.locality,
                "created_at": fav.created_at,
            }
            for fav, mess in rows
        ]

    # ------------------------------------------------------------------
    # Notifications
    # ------------------------------------------------------------------

    def list_notifications(self, user: User) -> dict[str, Any]:
        rows = self._db.scalars(
            select(Notification)
            .where(Notification.user_id == user.id)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
        ).all()
        unread = sum(1 for n in rows if not n.is_read)
        return {
            "unread_count": unread,
            "items": [
                {
                    "id": n.id,
                    "user_id": n.user_id,
                    "notification_type": n.notification_type,
                    "title": n.title,
                    "body": n.body,
                    "is_read": n.is_read,
                    "created_at": n.created_at,
                }
                for n in rows
            ],
        }

    def mark_notification_read(self, user: User, notification_id: int) -> dict[str, Any]:
        notif = self._db.get(Notification, notification_id)
        if notif is None:
            raise EngagementError(404, "Notification not found")
        if notif.user_id != user.id:
            raise EngagementError(403, "You can only update your own notifications")
        notif.is_read = True
        self._db.commit()
        self._db.refresh(notif)
        return {
            "id": notif.id,
            "user_id": notif.user_id,
            "notification_type": notif.notification_type,
            "title": notif.title,
            "body": notif.body,
            "is_read": notif.is_read,
            "created_at": notif.created_at,
        }

    def mark_all_notifications_read(self, user: User) -> int:
        result = self._db.execute(
            update(Notification)
            .where(Notification.user_id == user.id, Notification.is_read.is_(False))
            .values(is_read=True)
        )
        self._db.commit()
        return int(result.rowcount or 0)

    def _notify_mess_favourites(
        self,
        mess: Mess,
        *,
        notification_type: str,
        title: str,
        body: str,
    ) -> int:
        user_ids = self._db.scalars(
            select(Favourite.customer_id).where(Favourite.mess_id == mess.id)
        ).all()
        for uid in user_ids:
            self._add_notification(
                user_id=uid,
                notification_type=notification_type,
                title=title,
                body=body,
            )
        if user_ids:
            self._db.commit()
        return len(user_ids)

    def notify_price_drop(
        self,
        mess: Mess,
        *,
        thali_name: str,
        old_price: Decimal,
        new_price: Decimal,
    ) -> int:
        """Create price-drop notifications for customers who favourited the mess."""
        if new_price >= old_price:
            return 0
        return self._notify_mess_favourites(
            mess,
            notification_type="price_drop",
            title=f"Price drop at {mess.name}",
            body=f"{thali_name} dropped from {_format_inr(old_price)} to {_format_inr(new_price)}.",
        )

    def notify_nearby_offer(self, mess: Mess, *, coupon: Coupon) -> int:
        """Create offer notifications for customers who favourited the mess."""
        return self._notify_mess_favourites(
            mess,
            notification_type="nearby_offer",
            title=f"New offer at {mess.name}: {coupon.code}",
            body=coupon.title,
        )

    # ------------------------------------------------------------------
    # Complaints
    # ------------------------------------------------------------------

    def create_complaint(
        self,
        customer: User,
        *,
        mess_identifier: str | int,
        category: str,
        description: str,
    ) -> dict[str, Any]:
        cleaned_cat = category.strip().lower()
        if cleaned_cat not in ALLOWED_COMPLAINT_CATEGORIES:
            raise EngagementError(
                400,
                f"Invalid complaint category. Choose one of: {', '.join(ALLOWED_COMPLAINT_CATEGORIES)}",
            )
        cleaned_desc = description.strip()
        if len(cleaned_desc) < 10:
            raise EngagementError(400, "Complaint description must be at least 10 characters")

        mess = self._resolve_mess(mess_identifier)
        complaint = Complaint(
            customer_id=customer.id,
            mess_id=mess.id,
            category=cleaned_cat,
            description=cleaned_desc,
            status=ComplaintStatus.OPEN,
        )
        self._db.add(complaint)
        self._add_notification(
            user_id=customer.id,
            notification_type="complaint_submitted",
            title=f"Complaint received for {mess.name}",
            body=f"Your {cleaned_cat} complaint is open for Regional Admin review.",
        )
        self._db.commit()
        self._db.refresh(complaint)
        return {
            "id": complaint.id,
            "customer_id": complaint.customer_id,
            "mess_id": mess.id,
            "mess_slug": mess.slug,
            "mess_name": mess.name,
            "category": complaint.category,
            "description": complaint.description,
            "status": complaint.status.value,
            "owner_response": complaint.owner_response,
            "admin_notes": complaint.admin_notes,
            "created_at": complaint.created_at,
            "resolved_at": complaint.resolved_at,
        }

    def list_complaints(self, customer: User) -> list[dict[str, Any]]:
        rows = self._db.execute(
            select(Complaint, Mess)
            .join(Mess, Complaint.mess_id == Mess.id)
            .where(Complaint.customer_id == customer.id)
            .order_by(Complaint.created_at.desc(), Complaint.id.desc())
        ).all()
        return [
            {
                "id": c.id,
                "customer_id": c.customer_id,
                "mess_id": mess.id,
                "mess_slug": mess.slug,
                "mess_name": mess.name,
                "category": c.category,
                "description": c.description,
                "status": c.status.value,
                "owner_response": c.owner_response,
                "admin_notes": c.admin_notes,
                "created_at": c.created_at,
                "resolved_at": c.resolved_at,
            }
            for c, mess in rows
        ]
