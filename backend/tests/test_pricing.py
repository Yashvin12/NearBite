from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.db.models import DietaryPreference, DiscountType
from app.domain.pricing import CouponSpec, PricingEngine

NOW = datetime(2026, 12, 31, 12, 0, tzinfo=timezone.utc)


def _coupon(
    code: str = "NEAR20",
    *,
    coupon_id: int | None = 1,
    title: str = "Rs 20 off",
    discount_type: DiscountType = DiscountType.FLAT,
    discount_value: Decimal = Decimal("20.00"),
    max_discount_cap: Decimal | None = None,
    min_order_value: Decimal = Decimal("80.00"),
    applicable_categories: tuple[str, ...] = ("veg",),
    starts_at: datetime | None = None,
    expires_at: datetime = NOW + timedelta(days=30),
    usage_count: int = 10,
    usage_limit: int = 100,
    per_customer_limit: int = 2,
    is_active: bool = True,
) -> CouponSpec:
    return CouponSpec(
        coupon_id=coupon_id,
        code=code,
        title=title,
        discount_type=discount_type,
        discount_value=discount_value,
        max_discount_cap=max_discount_cap,
        min_order_value=min_order_value,
        applicable_categories=applicable_categories,
        starts_at=starts_at,
        expires_at=expires_at,
        usage_count=usage_count,
        usage_limit=usage_limit,
        per_customer_limit=per_customer_limit,
        is_active=is_active,
    )


def test_mess_b_with_coupon_beats_mess_a_on_effective_price() -> None:
    engine = PricingEngine()

    mess_a = engine.evaluate(
        original_price=Decimal("85.00"),
        dietary_preference=DietaryPreference.VEG,
        coupons=[],
        now=NOW,
    )
    mess_b = engine.evaluate(
        original_price=Decimal("100.00"),
        dietary_preference=DietaryPreference.VEG,
        coupons=[_coupon(code="NEAR20", discount_value=Decimal("20.00"))],
        now=NOW,
    )

    assert mess_a.original_price == Decimal("85.00")
    assert mess_a.final_price == Decimal("85.00")
    assert mess_a.applied_coupon is None

    assert mess_b.original_price == Decimal("100.00")
    assert mess_b.discount_amount == Decimal("20.00")
    assert mess_b.final_price == Decimal("80.00")
    assert mess_b.applied_coupon is not None
    assert mess_b.applied_coupon.code == "NEAR20"
    assert mess_b.final_price < mess_a.final_price
    assert mess_b.final_price <= Decimal("90.00")


def test_rejects_every_ineligible_coupon_condition_with_explicit_reason() -> None:
    engine = PricingEngine()
    coupons = [
        _coupon(code="PAUSED", is_active=False),
        _coupon(code="FUTURE", starts_at=NOW + timedelta(hours=1)),
        _coupon(code="EXPIRED", expires_at=NOW - timedelta(seconds=1)),
        _coupon(code="EXHAUSTED", usage_count=50, usage_limit=50),
        _coupon(code="USEDUP", coupon_id=77, per_customer_limit=1),
        _coupon(code="MIN120", min_order_value=Decimal("120.00")),
        _coupon(code="JAINONLY", applicable_categories=("jain",)),
    ]

    breakdown = engine.evaluate(
        original_price=Decimal("100.00"),
        dietary_preference=DietaryPreference.VEG,
        coupons=coupons,
        customer_redemption_by_coupon_id={77: 1},
        now=NOW,
    )

    assert breakdown.applied_coupon is None
    assert breakdown.discount_amount == Decimal("0.00")
    assert breakdown.final_price == Decimal("100.00")

    reasons = {r.code: r.reason for r in breakdown.rejected_coupons}
    assert reasons == {
        "PAUSED": "Offer paused",
        "FUTURE": "Offer not started yet",
        "EXPIRED": "Expired",
        "EXHAUSTED": "Usage limit reached",
        "USEDUP": "Per-customer limit reached",
        "MIN120": "Min order ₹120",
        "JAINONLY": "Only for jain",
    }


def test_percentage_coupon_respects_discount_cap_and_rounding() -> None:
    engine = PricingEngine()
    percent_capped = _coupon(
        code="PCT25CAP15",
        discount_type=DiscountType.PERCENT,
        discount_value=Decimal("25.00"),
        max_discount_cap=Decimal("15.00"),
        min_order_value=Decimal("50.00"),
        applicable_categories=("veg",),
    )

    result = engine.evaluate(
        original_price=Decimal("95.00"),
        dietary_preference=DietaryPreference.VEG,
        coupons=[percent_capped],
        now=NOW,
    )

    assert result.discount_amount == Decimal("15.00")
    assert result.final_price == Decimal("80.00")

    percent_uncapped = _coupon(
        code="PCT15",
        discount_type=DiscountType.PERCENT,
        discount_value=Decimal("15.00"),
        max_discount_cap=None,
        min_order_value=Decimal("50.00"),
        applicable_categories=("jain",),
    )
    jain_result = engine.evaluate(
        original_price=Decimal("95.00"),
        dietary_preference=DietaryPreference.JAIN,
        coupons=[percent_uncapped],
        now=NOW,
    )
    # 15% of 95.00 = 14.25
    assert jain_result.discount_amount == Decimal("14.25")
    assert jain_result.final_price == Decimal("80.75")


def test_picks_highest_discount_then_earliest_expiry_and_bounds_to_original_price() -> None:
    engine = PricingEngine()
    coupons = [
        _coupon(code="SAVE10", discount_value=Decimal("10.00"), expires_at=NOW + timedelta(days=5)),
        _coupon(code="SAVE25_LATE", discount_value=Decimal("25.00"), expires_at=NOW + timedelta(days=20)),
        _coupon(code="SAVE25_SOON", discount_value=Decimal("25.00"), expires_at=NOW + timedelta(days=2)),
    ]

    result = engine.evaluate(
        original_price=Decimal("90.00"),
        dietary_preference=DietaryPreference.VEG,
        coupons=coupons,
        now=NOW,
    )
    assert result.applied_coupon is not None
    assert result.applied_coupon.code == "SAVE25_SOON"
    assert result.final_price == Decimal("65.00")

    oversized = _coupon(code="FREE200", discount_value=Decimal("200.00"), min_order_value=Decimal("0.00"))
    clamped = engine.evaluate(
        original_price=Decimal("70.00"),
        dietary_preference=DietaryPreference.VEG,
        coupons=[oversized],
        fee_amount=Decimal("5.00"),
        now=NOW,
    )
    assert clamped.discount_amount == Decimal("70.00")
    assert clamped.fee_amount == Decimal("5.00")
    assert clamped.final_price == Decimal("5.00")


def test_negative_prices_and_fees_raise_value_error() -> None:
    engine = PricingEngine()
    with pytest.raises(ValueError):
        engine.evaluate(original_price=Decimal("-1.00"), dietary_preference=DietaryPreference.VEG, coupons=[])
    with pytest.raises(ValueError):
        engine.evaluate(
            original_price=Decimal("80.00"),
            dietary_preference=DietaryPreference.VEG,
            coupons=[],
            fee_amount=Decimal("-2.00"),
        )


def test_per_customer_limit_by_code_and_naive_datetime_expiry() -> None:
    engine = PricingEngine()
    naive_expired = _coupon(
        code="OLDNAIVE",
        coupon_id=None,
        expires_at=datetime(2025, 1, 1, 0, 0),  # naive datetime treated as UTC
    )
    code_limited = _coupon(
        code="ONCEONLY",
        coupon_id=None,
        per_customer_limit=1,
    )
    result = engine.evaluate(
        original_price=Decimal("100.00"),
        dietary_preference=DietaryPreference.VEG,
        coupons=[naive_expired, code_limited],
        customer_redemption_by_code={"ONCEONLY": 1},
        now=NOW,
    )
    assert result.applied_coupon is None
    assert {r.code: r.reason for r in result.rejected_coupons} == {
        "OLDNAIVE": "Expired",
        "ONCEONLY": "Per-customer limit reached",
    }
    assert engine.is_available_for_display(naive_expired, now=NOW) is False
    assert engine.is_available_for_display(_coupon(code="VALID"), now=NOW) is True
