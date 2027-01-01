import enum
import hashlib
import json
import math
import secrets
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import utcnow
from app.db.models import (
    Coupon,
    CouponRedemption,
    DietaryPreference,
    MealSlotType,
    MenuItem,
    Mess,
    Order,
    OrderStatus,
    Region,
    Thali,
    ThaliItem,
    VerifiedReview,
    VerifiedVisit,
    WeeklyMenuEntry,
)
from app.domain.geo import GeoRepository, haversine_distance_km
from app.domain.ports import CachePort
from app.domain.pricing import (
    CouponSpec,
    PriceBreakdown,
    PricingEngine,
    coupon_spec_from_model,
)

DEFAULT_CENTER_LAT = 18.5167
DEFAULT_CENTER_LNG = 73.8415
DEFAULT_RADIUS_KM = 25.0
DISCOVERY_CACHE_TTL_SECONDS = 30
DISCOVERY_CACHE_VERSION_KEY = "discovery:version"


def bump_discovery_cache(cache: CachePort | None) -> None:
    """Invalidate cached discovery entries after engagement/catalog mutations."""
    if cache is not None:
        cache.set(DISCOVERY_CACHE_VERSION_KEY, secrets.token_hex(6), ttl_seconds=3600)

SUPPORTED_LOCALITIES: tuple[tuple[str, float, float], ...] = (
    ("Deccan", 18.5167, 73.8415),
    ("Kothrud", 18.5074, 73.8077),
    ("Shivajinagar", 18.5308, 73.8475),
    ("FC Road", 18.5236, 73.8411),
    ("Viman Nagar", 18.5679, 73.9143),
)

LOCALITY_LOOKUP: dict[str, tuple[float, float]] = {
    name.lower(): (lat, lng) for name, lat, lng in SUPPORTED_LOCALITIES
}


class SortOption(str, enum.Enum):
    NEAREST = "nearest"
    LOWEST_FINAL_PRICE = "lowest_final_price"
    BEST_VALUE = "best_value"
    HIGHEST_RATED = "highest_rated"
    MOST_ORDERED = "most_ordered"
    MOST_VISITED = "most_visited"
    CURRENTLY_AVAILABLE = "currently_available"


@dataclass(frozen=True)
class LocalityInfo:
    name: str
    lat: float
    lng: float


@dataclass(frozen=True)
class DiscoveryFilters:
    q: str | None = None
    locality: str | None = None
    lat: float | None = None
    lng: float | None = None
    category: str | None = None
    dietary: DietaryPreference | None = None
    open_only: bool = False
    radius_km: float | None = None
    max_price: Decimal | None = None
    min_items: int | None = None
    sort_by: SortOption = SortOption.NEAREST
    customer_id: int | None = None


@dataclass(frozen=True)
class GeoOrigin:
    lat: float
    lng: float


@dataclass(frozen=True)
class _AggregatedRatings:
    overall: float
    review_count: int
    taste: float
    hygiene: float
    quantity: float
    affordability: float


@dataclass(frozen=True)
class _BatchContext:
    thalis_by_mess: dict[int, list[Thali]]
    thali_items_by_thali: dict[int, list[str]]
    coupons_by_mess: dict[int, list[CouponSpec]]
    customer_redemptions: dict[int, int]
    order_counts: dict[int, int]
    visit_counts: dict[int, int]
    ratings_by_mess: dict[int, _AggregatedRatings]
    weekly_by_mess: dict[int, list[WeeklyMenuEntry]]


def derive_mess_categories(mess: Mess, dietary: DietaryPreference) -> list[str]:
    categories: list[str] = [dietary.value]
    haystack = f"{mess.name} {mess.meal_plan} {mess.about}".lower()
    if "tiffin" in haystack and "tiffin" not in categories:
        categories.append("tiffin")
    if "student" in haystack and "student-mess" not in categories:
        categories.append("student-mess")
    return categories


_derive_categories = derive_mess_categories


def _derive_tags(mess: Mess, dietary: DietaryPreference, thali_name: str) -> list[str]:
    tags: list[str] = []
    if dietary == DietaryPreference.VEG:
        tags.append("Pure Veg")
    elif dietary == DietaryPreference.JAIN:
        tags.append("Jain")
    else:
        tags.append("Non-Veg")

    haystack = f"{mess.name} {mess.meal_plan} {mess.about} {thali_name}".lower()
    if "home" in haystack:
        tags.append("Home-style")
    if "tiffin" in haystack:
        tags.append("Tiffin")
    if "student" in haystack:
        tags.append("Student Mess")
    if mess.is_verified:
        tags.append("Verified")
    return tags[:4]


def serialize_coupon(coupon: CouponSpec) -> dict[str, Any]:
    return {
        "code": coupon.code,
        "title": coupon.title,
        "discount_type": coupon.discount_type.value,
        "discount_value": float(coupon.discount_value),
        "max_discount_cap": (
            float(coupon.max_discount_cap) if coupon.max_discount_cap is not None else None
        ),
        "min_order_value": float(coupon.min_order_value),
        "applicable_categories": list(coupon.applicable_categories),
        "expires_at": coupon.expires_at.isoformat(),
        "usage_count": coupon.usage_count,
        "usage_limit": coupon.usage_limit,
        "is_active": coupon.is_active,
    }


def load_customer_redemption_counts(
    db: Session,
    *,
    customer_id: int | None,
    coupon_ids: Sequence[int],
) -> dict[int, int]:
    """Return per-coupon redemption counts for a single customer."""
    if customer_id is None or not coupon_ids:
        return {}
    rows = db.execute(
        select(CouponRedemption.coupon_id, func.count(CouponRedemption.id))
        .where(
            CouponRedemption.user_id == customer_id,
            CouponRedemption.coupon_id.in_(coupon_ids),
        )
        .group_by(CouponRedemption.coupon_id)
    ).all()
    return {int(cid): int(cnt) for cid, cnt in rows}


def _serialize_pricing(breakdown: PriceBreakdown) -> dict[str, Any]:
    return {
        "original_price": float(breakdown.original_price),
        "discount_amount": float(breakdown.discount_amount),
        "fee_amount": float(breakdown.fee_amount),
        "final_price": float(breakdown.final_price),
        "applied_coupon": (
            serialize_coupon(breakdown.applied_coupon)
            if breakdown.applied_coupon is not None
            else None
        ),
        "rejected_coupons": [
            {"code": r.code, "reason": r.reason} for r in breakdown.rejected_coupons
        ],
    }


def _compute_best_value_score(
    *,
    final_price: Decimal,
    verified_item_count: int,
    overall_rating: float,
    distance_km: float,
    order_count: int,
    visit_count: int,
) -> float:
    price_score = max(0.0, 140.0 - float(final_price)) * 1.1
    item_score = verified_item_count * 6.0
    rating_score = overall_rating * 14.0
    distance_penalty = distance_km * 12.0
    activity_score = min(18.0, math.log10(order_count + visit_count + 1) * 7.0)
    return round(price_score + item_score + rating_score + activity_score - distance_penalty, 4)


def _format_weekly_menu(entries: Sequence[WeeklyMenuEntry], today: date) -> list[dict[str, Any]]:
    by_day: dict[int, dict[MealSlotType, WeeklyMenuEntry]] = defaultdict(dict)
    for entry in entries:
        by_day[entry.day_of_week][entry.meal_slot] = entry

    days: list[dict[str, Any]] = []
    for offset in range(7):
        day_date = today + timedelta(days=offset)
        day_idx = day_date.weekday()
        slots = by_day.get(day_idx)
        if not slots:
            continue

        lunch = slots.get(MealSlotType.LUNCH)
        dinner = slots.get(MealSlotType.DINNER)
        sample = lunch or dinner
        if sample is None:
            continue

        if offset == 0:
            day_key = "today"
            day_short = "Today"
        elif offset == 1:
            day_key = "tomorrow"
            day_short = "Tomorrow"
        else:
            day_key = day_date.strftime("%a").lower()
            day_short = day_date.strftime("%a")

        def _slot_payload(entry: WeeklyMenuEntry | None, label: str, fallback_window: str) -> dict[str, Any]:
            if entry is None:
                return {
                    "label": label,
                    "time_window": fallback_window,
                    "items": [],
                    "quantity_note": "Not scheduled",
                }
            return {
                "label": label,
                "time_window": entry.time_window,
                "items": list(entry.items_summary or []),
                "quantity_note": entry.quantity_note or "",
            }

        days.append(
            {
                "day_key": day_key,
                "day_short": day_short,
                "date_label": day_date.strftime("%a, %d %b"),
                "dietary": sample.dietary_preference.value,
                "lunch": _slot_payload(lunch, "Lunch", "12:00 - 3:00 PM"),
                "dinner": _slot_payload(dinner, "Dinner", "7:00 - 9:30 PM"),
            }
        )
    return days


class DiscoveryEngine:
    """Authoritative discovery, filtering, ranking, and comparison service (ADR-0002, ADR-0005)."""

    def __init__(
        self,
        db: Session,
        *,
        cache: CachePort | None = None,
        pricing_engine: PricingEngine | None = None,
    ) -> None:
        self._db = db
        self._cache = cache
        self._geo = GeoRepository(db)
        self._pricing = pricing_engine or PricingEngine()

    def list_localities(self) -> list[LocalityInfo]:
        return [LocalityInfo(name=name, lat=lat, lng=lng) for name, lat, lng in SUPPORTED_LOCALITIES]

    def _resolve_origin(
        self,
        *,
        lat: float | None = None,
        lng: float | None = None,
        locality: str | None = None,
    ) -> GeoOrigin:
        if lat is not None and lng is not None:
            return GeoOrigin(lat=lat, lng=lng)
        if locality:
            coords = LOCALITY_LOOKUP.get(locality.strip().lower())
            if coords is not None:
                return GeoOrigin(lat=coords[0], lng=coords[1])
        region = self._db.scalar(select(Region).where(Region.is_active.is_(True)).limit(1))
        if region is not None:
            return GeoOrigin(lat=region.center_lat, lng=region.center_lng)
        return GeoOrigin(lat=DEFAULT_CENTER_LAT, lng=DEFAULT_CENTER_LNG)

    def _cache_key(self, filters: DiscoveryFilters, origin: GeoOrigin) -> str:
        version = self._cache.get(DISCOVERY_CACHE_VERSION_KEY) if self._cache is not None else None
        payload = {
            "v": version or "0",
            "q": (filters.q or "").strip().lower(),
            "locality": (filters.locality or "").strip().lower(),
            "lat": round(origin.lat, 4),
            "lng": round(origin.lng, 4),
            "category": (filters.category or "all").strip().lower(),
            "dietary": filters.dietary.value if filters.dietary else "all",
            "open_only": filters.open_only,
            "radius_km": filters.radius_km,
            "max_price": str(filters.max_price) if filters.max_price is not None else None,
            "min_items": filters.min_items,
            "sort_by": filters.sort_by.value,
            "customer_id": filters.customer_id or "anon",
        }
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:24]
        return f"discovery:v1:{digest}"

    def _load_batch_context(
        self,
        mess_ids: Sequence[int],
        *,
        customer_id: int | None,
    ) -> _BatchContext:
        if not mess_ids:
            return _BatchContext(
                thalis_by_mess={},
                thali_items_by_thali={},
                coupons_by_mess={},
                customer_redemptions={},
                order_counts={},
                visit_counts={},
                ratings_by_mess={},
                weekly_by_mess={},
            )

        thalis = self._db.scalars(
            select(Thali).where(Thali.mess_id.in_(mess_ids), Thali.is_available.is_(True))
        ).all()
        thalis_by_mess: dict[int, list[Thali]] = defaultdict(list)
        thali_ids: list[int] = []
        for thali in thalis:
            thalis_by_mess[thali.mess_id].append(thali)
            thali_ids.append(thali.id)

        thali_items_by_thali: dict[int, list[str]] = defaultdict(list)
        if thali_ids:
            rows = self._db.execute(
                select(ThaliItem.thali_id, MenuItem.name)
                .join(MenuItem, ThaliItem.menu_item_id == MenuItem.id)
                .where(ThaliItem.thali_id.in_(thali_ids), MenuItem.is_available.is_(True))
            ).all()
            for thali_id, item_name in rows:
                thali_items_by_thali[thali_id].append(item_name)

        coupons = self._db.scalars(select(Coupon).where(Coupon.mess_id.in_(mess_ids))).all()
        coupons_by_mess: dict[int, list[CouponSpec]] = defaultdict(list)
        all_coupon_ids: list[int] = []
        for coupon in coupons:
            coupons_by_mess[coupon.mess_id].append(coupon_spec_from_model(coupon))
            all_coupon_ids.append(coupon.id)

        customer_redemptions = load_customer_redemption_counts(
            self._db,
            customer_id=customer_id,
            coupon_ids=all_coupon_ids,
        )

        order_rows = self._db.execute(
            select(Order.mess_id, func.count(Order.id))
            .where(Order.mess_id.in_(mess_ids), Order.status == OrderStatus.COMPLETED)
            .group_by(Order.mess_id)
        ).all()
        order_counts = {int(mid): int(cnt) for mid, cnt in order_rows}

        visit_rows = self._db.execute(
            select(VerifiedVisit.mess_id, func.count(VerifiedVisit.id))
            .where(VerifiedVisit.mess_id.in_(mess_ids))
            .group_by(VerifiedVisit.mess_id)
        ).all()
        visit_counts = {int(mid): int(cnt) for mid, cnt in visit_rows}

        review_rows = self._db.execute(
            select(
                VerifiedReview.mess_id,
                func.count(VerifiedReview.id),
                func.avg(VerifiedReview.overall),
                func.avg(VerifiedReview.taste),
                func.avg(VerifiedReview.hygiene),
                func.avg(VerifiedReview.quantity),
                func.avg(VerifiedReview.affordability),
            )
            .where(VerifiedReview.mess_id.in_(mess_ids))
            .group_by(VerifiedReview.mess_id)
        ).all()
        ratings_by_mess: dict[int, _AggregatedRatings] = {}
        for mid, cnt, overall, taste, hygiene, quantity, affordability in review_rows:
            ratings_by_mess[int(mid)] = _AggregatedRatings(
                overall=round(float(overall or 0.0), 2),
                review_count=int(cnt or 0),
                taste=round(float(taste or 0.0), 2),
                hygiene=round(float(hygiene or 0.0), 2),
                quantity=round(float(quantity or 0.0), 2),
                affordability=round(float(affordability or 0.0), 2),
            )

        weekly_rows = self._db.scalars(
            select(WeeklyMenuEntry).where(WeeklyMenuEntry.mess_id.in_(mess_ids))
        ).all()
        weekly_by_mess: dict[int, list[WeeklyMenuEntry]] = defaultdict(list)
        for entry in weekly_rows:
            weekly_by_mess[entry.mess_id].append(entry)

        return _BatchContext(
            thalis_by_mess=thalis_by_mess,
            thali_items_by_thali=thali_items_by_thali,
            coupons_by_mess=coupons_by_mess,
            customer_redemptions=customer_redemptions,
            order_counts=order_counts,
            visit_counts=visit_counts,
            ratings_by_mess=ratings_by_mess,
            weekly_by_mess=weekly_by_mess,
        )

    def _build_mess_record(
        self,
        *,
        mess: Mess,
        distance_km: float,
        ctx: _BatchContext,
        dietary_filter: DietaryPreference | None,
        min_items: int | None,
        current_time: datetime,
        today: date,
    ) -> tuple[dict[str, Any], Decimal] | None:
        candidate_thalis: list[Thali] = list(ctx.thalis_by_mess.get(mess.id, []))
        if dietary_filter is not None:
            candidate_thalis = [
                t for t in candidate_thalis if t.dietary_preference == dietary_filter
            ]
        if not candidate_thalis:
            return None

        coupon_specs: list[CouponSpec] = ctx.coupons_by_mess.get(mess.id, [])
        customer_redemptions: dict[int, int] = ctx.customer_redemptions

        evaluated_options: list[tuple[Thali, list[str], list[str], PriceBreakdown]] = []
        for thali in candidate_thalis:
            item_names: list[str] = list(ctx.thali_items_by_thali.get(thali.id, []))
            if min_items is not None and len(item_names) < min_items:
                continue
            thali_categories = _derive_categories(mess, thali.dietary_preference)
            breakdown = self._pricing.evaluate(
                original_price=Decimal(str(thali.original_price)),
                dietary_preference=thali.dietary_preference,
                item_categories=thali_categories,
                coupons=coupon_specs,
                customer_redemption_by_coupon_id=customer_redemptions,
                now=current_time,
            )
            evaluated_options.append((thali, item_names, thali_categories, breakdown))

        if not evaluated_options:
            return None

        evaluated_options.sort(
            key=lambda opt: (
                opt[3].final_price,
                0 if opt[0].is_signature else 1,
                -len(opt[1]),
                opt[0].id,
            )
        )
        chosen_thali, item_names, categories, pricing = evaluated_options[0]

        ratings: _AggregatedRatings = ctx.ratings_by_mess.get(
            mess.id,
            _AggregatedRatings(
                overall=0.0,
                review_count=0,
                taste=0.0,
                hygiene=0.0,
                quantity=0.0,
                affordability=0.0,
            ),
        )
        order_count: int = ctx.order_counts.get(mess.id, 0)
        visit_count: int = ctx.visit_counts.get(mess.id, 0)
        weekly_entries: list[WeeklyMenuEntry] = ctx.weekly_by_mess.get(mess.id, [])

        # Never surface expired, paused, exhausted, or per-customer-exhausted coupons.
        visible_coupons = [
            serialize_coupon(c)
            for c in coupon_specs
            if self._pricing.is_available_for_display(
                c,
                customer_redemption_by_coupon_id=customer_redemptions,
                now=current_time,
            )
        ]

        best_value_score = _compute_best_value_score(
            final_price=pricing.final_price,
            verified_item_count=len(item_names),
            overall_rating=ratings.overall,
            distance_km=distance_km,
            order_count=order_count,
            visit_count=visit_count,
        )
        tags = _derive_tags(mess, chosen_thali.dietary_preference, chosen_thali.name)
        thumbnail = mess.thumbnail_url or "/images/thali-hero.jpg"
        hero_images = list(mess.hero_images) if mess.hero_images else [thumbnail]

        record = {
            "id": mess.slug,
            "mess_id": mess.id,
            "slug": mess.slug,
            "name": mess.name,
            "locality": mess.locality,
            "address": mess.address,
            "distance_meters": int(round(distance_km * 1000.0)),
            "distance_km": round(distance_km, 3),
            "is_open": mess.is_open,
            "is_verified": mess.is_verified,
            "closes_at": mess.closes_at,
            "timings": mess.timings,
            "meal_plan": mess.meal_plan,
            "phone": mess.phone,
            "coordinates": {"lat": mess.lat, "lng": mess.lng},
            "categories": categories,
            "dietary": chosen_thali.dietary_preference.value,
            "tags": tags,
            "about": mess.about,
            "hero_images": hero_images,
            "thumbnail": thumbnail,
            "menu_image": thumbnail,
            "signature_thali_id": chosen_thali.id,
            "signature_thali_name": chosen_thali.name,
            "thali_items": item_names,
            "original_price": float(pricing.original_price),
            "effective_price": float(pricing.final_price),
            "verified_item_count": len(item_names),
            "order_count": order_count,
            "visit_count": visit_count,
            "best_value_score": best_value_score,
            "ratings": asdict(ratings),
            "coupons": visible_coupons,
            "pricing": _serialize_pricing(pricing),
            "weekly_menu": _format_weekly_menu(weekly_entries, today),
        }
        return record, pricing.final_price

    def search(
        self,
        filters: DiscoveryFilters,
        *,
        now: datetime | None = None,
    ) -> list[dict[str, Any]]:
        origin = self._resolve_origin(
            lat=filters.lat,
            lng=filters.lng,
            locality=filters.locality,
        )
        cache_key = self._cache_key(filters, origin)

        if self._cache is not None and now is None:
            cached = self._cache.get(cache_key)
            if cached is not None:
                return json.loads(cached)

        current_time = now or utcnow()
        today = current_time.date()
        effective_radius_km = filters.radius_km if filters.radius_km is not None else DEFAULT_RADIUS_KM

        nearby = self._geo.find_messes_within_radius(
            center_lat=origin.lat,
            center_lng=origin.lng,
            radius_km=effective_radius_km,
        )
        if filters.open_only:
            nearby = [item for item in nearby if item.mess.is_open]

        ctx = self._load_batch_context(
            [item.mess.id for item in nearby],
            customer_id=filters.customer_id,
        )

        search_term = (filters.q or "").strip().lower()
        category_filter = (filters.category or "").strip().lower()
        if category_filter == "all":
            category_filter = ""

        results: list[dict[str, Any]] = []
        for item in nearby:
            built = self._build_mess_record(
                mess=item.mess,
                distance_km=item.distance_km,
                ctx=ctx,
                dietary_filter=filters.dietary,
                min_items=filters.min_items,
                current_time=current_time,
                today=today,
            )
            if built is None:
                continue
            record, final_price_dec = built

            if category_filter and category_filter not in record["categories"]:
                continue

            if filters.max_price is not None and final_price_dec > filters.max_price:
                continue

            if search_term:
                weekly_items = [
                    dish
                    for day in record["weekly_menu"]
                    for dish in (day["lunch"]["items"] + day["dinner"]["items"])
                ]
                haystack = " ".join(
                    [
                        record["name"],
                        record["locality"],
                        record["signature_thali_name"],
                        *record["tags"],
                        *record["thali_items"],
                        *weekly_items,
                    ]
                ).lower()
                if search_term not in haystack:
                    continue

            results.append(record)

        sort_by = filters.sort_by
        if sort_by == SortOption.LOWEST_FINAL_PRICE:
            results.sort(key=lambda r: (r["pricing"]["final_price"], r["distance_meters"]))
        elif sort_by == SortOption.HIGHEST_RATED:
            results.sort(
                key=lambda r: (
                    -r["ratings"]["overall"],
                    -r["ratings"]["review_count"],
                    r["distance_meters"],
                )
            )
        elif sort_by == SortOption.MOST_ORDERED:
            results.sort(key=lambda r: (-r["order_count"], r["distance_meters"]))
        elif sort_by == SortOption.MOST_VISITED:
            results.sort(key=lambda r: (-r["visit_count"], r["distance_meters"]))
        elif sort_by == SortOption.CURRENTLY_AVAILABLE:
            results.sort(key=lambda r: (0 if r["is_open"] else 1, r["distance_meters"]))
        elif sort_by == SortOption.BEST_VALUE:
            results.sort(key=lambda r: (-r["best_value_score"], r["distance_meters"]))
        else:
            results.sort(key=lambda r: (r["distance_meters"], r["pricing"]["final_price"]))

        if self._cache is not None and now is None:
            self._cache.set(cache_key, json.dumps(results), ttl_seconds=DISCOVERY_CACHE_TTL_SECONDS)

        return results

    def _find_mess_by_identifier(self, identifier: str) -> Mess | None:
        cleaned = identifier.strip()
        if cleaned.isdigit():
            mess = self._db.scalar(select(Mess).where(Mess.id == int(cleaned)))
            if mess is not None:
                return mess
        return self._db.scalar(select(Mess).where(Mess.slug == cleaned))

    def get_mess_detail(
        self,
        identifier: str,
        *,
        lat: float | None = None,
        lng: float | None = None,
        customer_id: int | None = None,
        now: datetime | None = None,
    ) -> dict[str, Any] | None:
        mess = self._find_mess_by_identifier(identifier)
        if mess is None:
            return None

        origin = self._resolve_origin(lat=lat, lng=lng)
        distance_km = haversine_distance_km(origin.lat, origin.lng, mess.lat, mess.lng)
        current_time = now or utcnow()
        ctx = self._load_batch_context([mess.id], customer_id=customer_id)
        built = self._build_mess_record(
            mess=mess,
            distance_km=distance_km,
            ctx=ctx,
            dietary_filter=None,
            min_items=None,
            current_time=current_time,
            today=current_time.date(),
        )
        return built[0] if built is not None else None

    def compare(
        self,
        identifiers: Sequence[str],
        *,
        lat: float | None = None,
        lng: float | None = None,
        customer_id: int | None = None,
        now: datetime | None = None,
    ) -> list[dict[str, Any]]:
        seen: set[int] = set()
        messes: list[Mess] = []
        for raw_id in identifiers:
            mess = self._find_mess_by_identifier(raw_id)
            if mess is not None and mess.id not in seen:
                seen.add(mess.id)
                messes.append(mess)
        if not messes:
            return []

        origin = self._resolve_origin(lat=lat, lng=lng)
        current_time = now or utcnow()
        today = current_time.date()
        ctx = self._load_batch_context([m.id for m in messes], customer_id=customer_id)
        records: list[dict[str, Any]] = []
        for mess in messes:
            distance_km = haversine_distance_km(origin.lat, origin.lng, mess.lat, mess.lng)
            built = self._build_mess_record(
                mess=mess,
                distance_km=distance_km,
                ctx=ctx,
                dietary_filter=None,
                min_items=None,
                current_time=current_time,
                today=today,
            )
            if built is not None:
                records.append(built[0])
        records.sort(key=lambda r: (r["pricing"]["final_price"], r["distance_meters"]))
        return records
