from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from app.core.security import utcnow
from app.db.models import Coupon, DietaryPreference, DiscountType

TWO_PLACES = Decimal("0.01")


def _quantize_money(value: Decimal) -> Decimal:
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def _format_inr(amount: Decimal) -> str:
    quantized = _quantize_money(amount)
    if quantized == quantized.to_integral_value():
        return f"₹{int(quantized)}"
    return f"₹{quantized}"


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


@dataclass(frozen=True)
class CouponSpec:
    """Immutable coupon value object accepted by the pure PricingEngine seam."""

    code: str
    title: str
    discount_type: DiscountType
    discount_value: Decimal
    min_order_value: Decimal
    expires_at: datetime
    usage_count: int
    usage_limit: int
    per_customer_limit: int = 1
    max_discount_cap: Decimal | None = None
    applicable_categories: tuple[str, ...] = ()
    starts_at: datetime | None = None
    is_active: bool = True
    coupon_id: int | None = None


def coupon_spec_from_model(coupon: Coupon) -> CouponSpec:
    return CouponSpec(
        coupon_id=coupon.id,
        code=coupon.code,
        title=coupon.title,
        discount_type=coupon.discount_type,
        discount_value=Decimal(str(coupon.discount_value)),
        max_discount_cap=(
            Decimal(str(coupon.max_discount_cap))
            if coupon.max_discount_cap is not None
            else None
        ),
        min_order_value=Decimal(str(coupon.min_order_value)),
        applicable_categories=tuple(coupon.applicable_categories or ()),
        starts_at=coupon.starts_at,
        expires_at=coupon.expires_at,
        usage_count=coupon.usage_count,
        usage_limit=coupon.usage_limit,
        per_customer_limit=coupon.per_customer_limit,
        is_active=coupon.is_active,
    )


@dataclass(frozen=True)
class RejectedCoupon:
    code: str
    reason: str


@dataclass(frozen=True)
class PriceBreakdown:
    original_price: Decimal
    discount_amount: Decimal
    fee_amount: Decimal
    final_price: Decimal
    applied_coupon: CouponSpec | None
    rejected_coupons: tuple[RejectedCoupon, ...]


class PricingEngine:
    """Single authoritative domain seam for coupon validation and Effective Price (ADR-0002)."""

    def is_available_for_display(
        self,
        coupon: CouponSpec,
        *,
        customer_redemption_by_coupon_id: Mapping[int, int] | None = None,
        customer_redemption_by_code: Mapping[str, int] | None = None,
        now: datetime | None = None,
    ) -> bool:
        """True only when a coupon is active, inside its validity window, and redeemable."""
        current_time = _ensure_utc(now or utcnow())
        if not coupon.is_active:
            return False
        if coupon.starts_at is not None and _ensure_utc(coupon.starts_at) > current_time:
            return False
        if _ensure_utc(coupon.expires_at) <= current_time:
            return False
        if coupon.usage_count >= coupon.usage_limit:
            return False
        if coupon.per_customer_limit > 0:
            id_counts = customer_redemption_by_coupon_id or {}
            code_counts = customer_redemption_by_code or {}
            used = 0
            if coupon.coupon_id is not None and coupon.coupon_id in id_counts:
                used = id_counts[coupon.coupon_id]
            elif coupon.code in code_counts:
                used = code_counts[coupon.code]
            if used >= coupon.per_customer_limit:
                return False
        return True

    def _rejection_reason(
        self,
        *,
        coupon: CouponSpec,
        original_price: Decimal,
        eligible_categories: set[str],
        customer_used: int,
        current_time: datetime,
    ) -> str | None:
        if not coupon.is_active:
            return "Offer paused"
        if coupon.starts_at is not None and _ensure_utc(coupon.starts_at) > current_time:
            return "Offer not started yet"
        if _ensure_utc(coupon.expires_at) <= current_time:
            return "Expired"
        if coupon.usage_count >= coupon.usage_limit:
            return "Usage limit reached"
        if coupon.per_customer_limit > 0 and customer_used >= coupon.per_customer_limit:
            return "Per-customer limit reached"
        if original_price < _quantize_money(coupon.min_order_value):
            return f"Min order {_format_inr(coupon.min_order_value)}"
        if coupon.applicable_categories:
            allowed = {cat.strip().lower() for cat in coupon.applicable_categories}
            if eligible_categories.isdisjoint(allowed):
                return f"Only for {', '.join(coupon.applicable_categories)}"
        return None

    def _compute_discount(self, *, coupon: CouponSpec, original_price: Decimal) -> Decimal:
        if coupon.discount_type == DiscountType.FLAT:
            raw = coupon.discount_value
        else:
            raw = (original_price * coupon.discount_value) / Decimal("100")

        if coupon.max_discount_cap is not None:
            raw = min(raw, coupon.max_discount_cap)

        bounded = max(Decimal("0.00"), min(raw, original_price))
        return _quantize_money(bounded)

    def evaluate(
        self,
        *,
        original_price: Decimal,
        dietary_preference: DietaryPreference | str,
        coupons: Sequence[CouponSpec],
        item_categories: Sequence[str] = (),
        customer_redemption_by_coupon_id: Mapping[int, int] | None = None,
        customer_redemption_by_code: Mapping[str, int] | None = None,
        fee_amount: Decimal = Decimal("0.00"),
        now: datetime | None = None,
    ) -> PriceBreakdown:
        """Evaluate eligible vs rejected coupons and return the best Effective Price."""
        base_price = _quantize_money(Decimal(str(original_price)))
        fee = _quantize_money(Decimal(str(fee_amount)))
        if base_price < Decimal("0.00"):
            raise ValueError("Original Price must be non-negative")
        if fee < Decimal("0.00"):
            raise ValueError("Fee amount must be non-negative")

        dietary_value = (
            dietary_preference.value
            if isinstance(dietary_preference, DietaryPreference)
            else str(dietary_preference)
        ).strip().lower()
        eligible_categories = {dietary_value} | {
            cat.strip().lower() for cat in item_categories if cat.strip()
        }
        current_time = _ensure_utc(now or utcnow())
        id_counts = customer_redemption_by_coupon_id or {}
        code_counts = customer_redemption_by_code or {}

        rejected: list[RejectedCoupon] = []
        best_coupon: CouponSpec | None = None
        best_discount = Decimal("0.00")

        for coupon in coupons:
            customer_used = 0
            if coupon.coupon_id is not None and coupon.coupon_id in id_counts:
                customer_used = id_counts[coupon.coupon_id]
            elif coupon.code in code_counts:
                customer_used = code_counts[coupon.code]

            reason = self._rejection_reason(
                coupon=coupon,
                original_price=base_price,
                eligible_categories=eligible_categories,
                customer_used=customer_used,
                current_time=current_time,
            )
            if reason is not None:
                rejected.append(RejectedCoupon(code=coupon.code, reason=reason))
                continue

            discount = self._compute_discount(coupon=coupon, original_price=base_price)
            if discount <= Decimal("0.00"):
                rejected.append(RejectedCoupon(code=coupon.code, reason="No discount applicable"))
                continue

            is_better = False
            if best_coupon is None:
                is_better = True
            elif discount > best_discount:
                is_better = True
            elif discount == best_discount:
                best_exp = _ensure_utc(best_coupon.expires_at)
                cand_exp = _ensure_utc(coupon.expires_at)
                if cand_exp < best_exp or (cand_exp == best_exp and coupon.code < best_coupon.code):
                    is_better = True

            if is_better:
                best_discount = discount
                best_coupon = coupon

        final_price = _quantize_money(max(Decimal("0.00"), base_price - best_discount + fee))
        return PriceBreakdown(
            original_price=base_price,
            discount_amount=best_discount,
            fee_amount=fee,
            final_price=final_price,
            applied_coupon=best_coupon,
            rejected_coupons=tuple(rejected),
        )
