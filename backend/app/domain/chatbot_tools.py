"""Read-only data & tool service for the external n8n chatbot workflow (ADR-0002, ADR-0003, ADR-0004).

Reuses DiscoveryEngine and PricingEngine for all live catalog, availability,
Menu Item count, and Coupon evaluation logic. Strictly read-only: never mutates
Mess, Thali, Menu Item, Coupon, Order, Subscription, Verified Visit, or Complaint tables.
"""

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import utcnow
from app.db.models import (
    Coupon,
    MenuItem,
    Mess,
    OrderStatus,
    Thali,
    ThaliItem,
    User,
    VerificationStatus,
)
from app.domain.discovery import (
    DiscoveryEngine,
    DiscoveryFilters,
    derive_mess_categories,
    load_customer_redemption_counts,
    serialize_coupon,
)
from app.domain.engagement import EngagementService
from app.domain.ports import CachePort
from app.domain.pricing import PricingEngine, coupon_spec_from_model

ACTIVE_ORDER_STATUSES: frozenset[str] = frozenset(
    {OrderStatus.CONFIRMED.value, OrderStatus.PREPARING.value}
)


def _compact_coupon(serialized: dict[str, Any] | None) -> dict[str, Any] | None:
    if serialized is None:
        return None
    return {
        "code": serialized["code"],
        "title": serialized["title"],
        "discount_type": serialized["discount_type"],
        "discount_value": serialized["discount_value"],
        "max_discount_cap": serialized.get("max_discount_cap"),
        "min_order_value": serialized["min_order_value"],
        "expires_at": serialized["expires_at"],
    }


def _compact_discovery_item(record: dict[str, Any]) -> dict[str, Any]:
    pricing = record["pricing"]
    ratings = record["ratings"]
    return {
        "id": record["id"],
        "mess_id": record["mess_id"],
        "slug": record["slug"],
        "name": record["name"],
        "locality": record["locality"],
        "distance_km": record["distance_km"],
        "is_open": record["is_open"],
        "is_verified": record["is_verified"],
        "dietary": record["dietary"],
        "signature_thali_name": record["signature_thali_name"],
        "thali_items": record["thali_items"],
        "verified_item_count": record["verified_item_count"],
        "original_price": record["original_price"],
        "effective_price": record["effective_price"],
        "discount_amount": pricing["discount_amount"],
        "applied_coupon": _compact_coupon(pricing["applied_coupon"]),
        "rejected_coupons": pricing["rejected_coupons"],
        "rating": ratings["overall"],
        "review_count": ratings["review_count"],
        "best_value_score": record["best_value_score"],
    }


class ChatbotToolService:
    """Strictly read-only facade over DiscoveryEngine and PricingEngine for chatbot tools."""

    def __init__(
        self,
        db: Session,
        settings: Settings,
        *,
        cache: CachePort | None = None,
        pricing_engine: PricingEngine | None = None,
    ) -> None:
        self._db = db
        self._settings = settings
        self._pricing = pricing_engine or PricingEngine()
        self._cache = cache
        self._discovery = DiscoveryEngine(db=db, cache=cache, pricing_engine=self._pricing)

    def discover_messes(
        self,
        filters: DiscoveryFilters,
        *,
        limit: int = 10,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        records = self._discovery.search(filters, now=now)
        if records:
            mess_ids = [r["mess_id"] for r in records]
            rejected_ids = set(
                self._db.scalars(
                    select(Mess.id).where(
                        Mess.id.in_(mess_ids),
                        Mess.verification_status == VerificationStatus.REJECTED,
                    )
                ).all()
            )
            if rejected_ids:
                records = [r for r in records if r["mess_id"] not in rejected_ids]

        bounded = records[:limit]
        messes = [_compact_discovery_item(record) for record in bounded]
        return {
            "count": len(messes),
            "filters": {
                "q": filters.q,
                "locality": filters.locality,
                "lat": filters.lat,
                "lng": filters.lng,
                "dietary": filters.dietary.value if filters.dietary is not None else None,
                "radius_km": filters.radius_km,
                "max_price": float(filters.max_price) if filters.max_price is not None else None,
                "min_items": filters.min_items,
                "open_only": filters.open_only,
                "sort_by": filters.sort_by.value,
                "limit": limit,
            },
            "messes": messes,
        }

    def _build_thali_breakdowns(
        self,
        *,
        mess: Mess,
        customer_id: int | None,
        current_time: datetime,
    ) -> list[dict[str, Any]]:
        thalis = self._db.scalars(
            select(Thali)
            .where(Thali.mess_id == mess.id, Thali.is_available.is_(True))
            .order_by(Thali.is_signature.desc(), Thali.id.asc())
        ).all()
        if not thalis:
            return []

        thali_ids = [t.id for t in thalis]
        item_rows = self._db.execute(
            select(
                ThaliItem.thali_id,
                MenuItem.name,
                ThaliItem.quantity_spec,
                MenuItem.quantity_note,
                MenuItem.dietary_preference,
            )
            .join(MenuItem, ThaliItem.menu_item_id == MenuItem.id)
            .where(ThaliItem.thali_id.in_(thali_ids), MenuItem.is_available.is_(True))
            .order_by(ThaliItem.id.asc())
        ).all()
        items_by_thali: dict[int, list[dict[str, Any]]] = {tid: [] for tid in thali_ids}
        for tid, name, qty_spec, qty_note, dietary in item_rows:
            items_by_thali[tid].append(
                {
                    "name": name,
                    "quantity_spec": qty_spec or qty_note,
                    "dietary": dietary.value,
                }
            )

        coupons = self._db.scalars(select(Coupon).where(Coupon.mess_id == mess.id)).all()
        coupon_specs = [coupon_spec_from_model(c) for c in coupons]
        customer_redemptions = load_customer_redemption_counts(
            self._db,
            customer_id=customer_id,
            coupon_ids=[c.id for c in coupons],
        )

        breakdowns: list[dict[str, Any]] = []
        for thali in thalis:
            categories = derive_mess_categories(mess, thali.dietary_preference)
            pricing = self._pricing.evaluate(
                original_price=Decimal(str(thali.original_price)),
                dietary_preference=thali.dietary_preference,
                item_categories=categories,
                coupons=coupon_specs,
                customer_redemption_by_coupon_id=customer_redemptions,
                now=current_time,
            )
            items = items_by_thali.get(thali.id, [])
            applied = (
                _compact_coupon(serialize_coupon(pricing.applied_coupon))
                if pricing.applied_coupon is not None
                else None
            )
            breakdowns.append(
                {
                    "thali_id": thali.id,
                    "name": thali.name,
                    "dietary": thali.dietary_preference.value,
                    "is_signature": thali.is_signature,
                    "items": items,
                    "verified_item_count": len(items),
                    "original_price": float(pricing.original_price),
                    "effective_price": float(pricing.final_price),
                    "discount_amount": float(pricing.discount_amount),
                    "applied_coupon": applied,
                    "rejected_coupons": [
                        {"code": r.code, "reason": r.reason} for r in pricing.rejected_coupons
                    ],
                }
            )
        return breakdowns

    def get_mess_detail(
        self,
        identifier: str,
        *,
        lat: float | None = None,
        lng: float | None = None,
        customer_id: int | None = None,
        now: datetime | None = None,
    ) -> dict[str, Any] | None:
        current_time = now or utcnow()
        record = self._discovery.get_mess_detail(
            identifier,
            lat=lat,
            lng=lng,
            customer_id=customer_id,
            now=current_time,
        )
        if record is None:
            return None

        mess = self._db.get(Mess, record["mess_id"])
        thali_breakdowns = (
            self._build_thali_breakdowns(
                mess=mess,
                customer_id=customer_id,
                current_time=current_time,
            )
            if mess is not None
            else []
        )

        compact = _compact_discovery_item(record)
        compact.update(
            {
                "address": record["address"],
                "phone": record["phone"],
                "timings": record["timings"],
                "closes_at": record["closes_at"],
                "meal_plan": record["meal_plan"],
                "ratings": record["ratings"],
                "thalis": thali_breakdowns,
                "weekly_menu": record["weekly_menu"],
            }
        )
        return compact

    def get_customer_activity(self, customer: User) -> dict[str, Any]:
        engagement = EngagementService(
            db=self._db,
            settings=self._settings,
            pricing_engine=self._pricing,
            cache=self._cache,
        )
        compact_orders = [
            {
                "id": o["id"],
                "mess_id": o["mess_id"],
                "mess_slug": o["mess_slug"],
                "mess_name": o["mess_name"],
                "thali_name": o["thali_name"],
                "original_price": o["original_price"],
                "discount_amount": o["discount_amount"],
                "effective_price": o["final_price"],
                "applied_coupon": o["coupon_code"],
                "status": o["status"],
                "payment_status": o["payment_status"],
                "created_at": o["created_at"],
            }
            for o in engagement.list_orders(customer)
        ]

        return {
            "customer_id": customer.id,
            "active_orders": [o for o in compact_orders if o["status"] in ACTIVE_ORDER_STATUSES],
            "past_orders": [o for o in compact_orders if o["status"] not in ACTIVE_ORDER_STATUSES],
            "subscriptions": engagement.list_subscriptions(customer),
            "verified_visits": engagement.list_verified_visits(customer),
            "complaints": engagement.list_complaints(customer),
        }
