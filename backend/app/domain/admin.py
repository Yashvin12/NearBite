"""Regional Admin Portal domain module (ADR-0001, ADR-0002, ADR-0005).

All queries, KPIs, map layers, verification transitions, complaints,
owner broadcasts, anomaly detection, and report exports are strictly scoped
to messes physically located inside the assigned Region's center coordinate
and configurable radius via ``GeoRepository``.
"""

from __future__ import annotations

import csv
import io
import json
import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Literal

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
    Mess,
    Notification,
    Order,
    OrderStatus,
    PendingChangeProposal,
    ProposalStatus,
    Region,
    Subscription,
    SubscriptionStatus,
    Thali,
    ThaliItem,
    User,
    VerificationStatus,
    VerifiedReview,
    VerifiedVisit,
)
from app.domain.discovery import SUPPORTED_LOCALITIES, bump_discovery_cache
from app.domain.geo import GeoRepository, MessDistance, haversine_distance_km
from app.domain.ports import CachePort
from app.domain.pricing import PricingEngine, coupon_spec_from_model

AFFORDABLE_THRESHOLD_INR = Decimal("90.00")
PRICE_SWING_THRESHOLD_PCT = 25.0
HIGH_PRICE_SWING_PCT = 40.0
PRICE_ANOMALY_WINDOW_DAYS = 30
HIGH_DISCOUNT_THRESHOLD_PCT = 60.0
REVIEW_BURST_WINDOW_HOURS = 24
REVIEW_BURST_MIN_COUNT = 3
DUPLICATE_REVIEW_MIN_LEN = 10
COUPON_BURST_MIN_COUNT = 3
COMPLAINT_CLUSTER_MIN_OPEN = 2
MIN_REGION_RADIUS_KM = 0.5
MAX_REGION_RADIUS_KM = 100.0
HIGHLY_RATED_THRESHOLD = 4.0

_NORMALIZE_RE = re.compile(r"[^a-z0-9\s]+")
_PRICE_KEYS = ("original_price", "price", "new_price")


class AdminError(Exception):
    """Structured domain error for Regional Admin operations."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _round_money(value: Decimal | float) -> float:
    return round(float(value), 2)


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return cleaned or "region"


def _csv_safe(value: Any) -> Any:
    """Neutralize CSV formula injection for spreadsheet consumers."""
    if isinstance(value, str) and value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{value}"
    return value


def _normalize_comment(text: str) -> str:
    return " ".join(_NORMALIZE_RE.sub(" ", text.lower()).split())


def _extract_price(state: dict[str, Any] | None) -> float | None:
    if not isinstance(state, dict):
        return None
    for key in _PRICE_KEYS:
        raw = state.get(key)
        if raw is None or isinstance(raw, bool):
            continue
        try:
            return float(raw)
        except (TypeError, ValueError):
            continue
    return None


@dataclass(frozen=True)
class RegionConfigView:
    id: int
    name: str
    center_lat: float
    center_lng: float
    radius_km: float
    is_active: bool


@dataclass(frozen=True)
class _ScopedContext:
    region: Region
    mess_distances: list[MessDistance]
    mess_by_id: dict[int, Mess]
    distance_by_id: dict[int, float]
    mess_ids: list[int]


@dataclass(frozen=True)
class _ThaliEvaluation:
    thali: Thali
    mess: Mess
    verified_item_count: int
    original_price: Decimal
    effective_price: Decimal
    discount_amount: Decimal
    applied_coupon_code: str | None
    rejected_coupon_count: int


class RegionalAdminService:
    """Deep domain service powering all Regional Admin oversight capabilities."""

    def __init__(self, db: Session, cache: CachePort | None = None) -> None:
        self._db = db
        self._cache = cache
        self._geo = GeoRepository(db)
        self._pricing = PricingEngine()

    def _require_region(self, admin: User) -> Region:
        if admin.region_id is None:
            raise AdminError(400, "No Region assigned to this Regional Admin account")
        region = self._db.get(Region, admin.region_id)
        if region is None:
            raise AdminError(404, "Assigned Region not found")
        return region

    def _load_scope(self, admin: User) -> _ScopedContext:
        region = self._require_region(admin)
        distances = self._geo.find_messes_within_radius(
            center_lat=region.center_lat,
            center_lng=region.center_lng,
            radius_km=region.radius_km,
            region_id=None,
        )
        mess_by_id = {item.mess.id: item.mess for item in distances}
        distance_by_id = {item.mess.id: item.distance_km for item in distances}
        return _ScopedContext(
            region=region,
            mess_distances=distances,
            mess_by_id=mess_by_id,
            distance_by_id=distance_by_id,
            mess_ids=list(mess_by_id.keys()),
        )

    def _region_config(self, region: Region) -> RegionConfigView:
        return RegionConfigView(
            id=region.id,
            name=region.name,
            center_lat=region.center_lat,
            center_lng=region.center_lng,
            radius_km=float(region.radius_km),
            is_active=region.is_active,
        )

    def _region_dict(self, region: Region) -> dict[str, Any]:
        return asdict(self._region_config(region))

    def _iter_price_changes(
        self,
        scope: _ScopedContext,
        *,
        since: datetime | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        if not scope.mess_ids:
            return []
        stmt = (
            select(AuditLog)
            .where(
                AuditLog.mess_id.in_(scope.mess_ids),
                AuditLog.entity_type == "thali",
            )
            .order_by(AuditLog.created_at.desc())
        )
        if since is not None:
            stmt = stmt.where(AuditLog.created_at >= since)
        changes: list[dict[str, Any]] = []
        for log in self._db.scalars(stmt).all():
            old_p = _extract_price(log.before_state_json)
            new_p = _extract_price(log.after_state_json)
            if old_p is None or new_p is None or old_p <= 0 or old_p == new_p:
                continue
            pct = round(((new_p - old_p) / old_p) * 100.0, 1)
            mess = scope.mess_by_id.get(log.mess_id) if log.mess_id is not None else None
            if mess is None:
                continue
            thali_name = (
                (log.after_state_json or {}).get("name")
                or (log.before_state_json or {}).get("name")
                or f"Thali #{log.entity_id}"
            )
            changes.append(
                {
                    "audit_log_id": log.id,
                    "mess_id": mess.id,
                    "mess_name": mess.name,
                    "thali_name": str(thali_name),
                    "old_price": _round_money(old_p),
                    "new_price": _round_money(new_p),
                    "change_pct": pct,
                    "action": log.action,
                    "created_at": _ensure_utc(log.created_at).isoformat(),
                }
            )
            if limit is not None and len(changes) >= limit:
                break
        return changes

    def _load_thalis_and_coupons(
        self,
        scope: _ScopedContext,
        *,
        now: datetime,
    ) -> tuple[list[_ThaliEvaluation], dict[int, list[Coupon]]]:
        if not scope.mess_ids:
            return [], {}
        thalis = list(
            self._db.scalars(select(Thali).where(Thali.mess_id.in_(scope.mess_ids))).all()
        )
        coupons = list(
            self._db.scalars(select(Coupon).where(Coupon.mess_id.in_(scope.mess_ids))).all()
        )
        coupons_by_mess: dict[int, list[Coupon]] = defaultdict(list)
        for c in coupons:
            coupons_by_mess[c.mess_id].append(c)

        item_counts: dict[int, int] = {}
        if thalis:
            rows = self._db.execute(
                select(ThaliItem.thali_id, func.count(ThaliItem.id))
                .where(ThaliItem.thali_id.in_([t.id for t in thalis]))
                .group_by(ThaliItem.thali_id)
            ).all()
            item_counts = {int(tid): int(cnt) for tid, cnt in rows}

        evals: list[_ThaliEvaluation] = []
        for thali in thalis:
            mess = scope.mess_by_id[thali.mess_id]
            specs = [coupon_spec_from_model(c) for c in coupons_by_mess.get(mess.id, [])]
            breakdown = self._pricing.evaluate(
                original_price=Decimal(str(thali.original_price)),
                coupons=specs,
                dietary_preference=thali.dietary_preference,
                now=now,
            )
            evals.append(
                _ThaliEvaluation(
                    thali=thali,
                    mess=mess,
                    verified_item_count=item_counts.get(thali.id, 0),
                    original_price=breakdown.original_price,
                    effective_price=breakdown.final_price,
                    discount_amount=breakdown.discount_amount,
                    applied_coupon_code=(
                        breakdown.applied_coupon.code if breakdown.applied_coupon else None
                    ),
                    rejected_coupon_count=len(breakdown.rejected_coupons),
                )
            )
        return evals, coupons_by_mess

    def _record_audit(
        self,
        *,
        actor_id: int,
        mess_id: int | None,
        action: str,
        entity_type: str,
        entity_id: int | str,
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
        self._db.add(entry)
        return entry

    def _count_complaints_by_category(self, complaints: list[Complaint]) -> list[dict[str, Any]]:
        buckets: dict[str, dict[str, int]] = defaultdict(
            lambda: {"total_count": 0, "open_count": 0, "resolved_count": 0}
        )
        for comp in complaints:
            key = (comp.category or "other").strip().lower()
            buckets[key]["total_count"] += 1
            if comp.status in (ComplaintStatus.OPEN, ComplaintStatus.INVESTIGATING):
                buckets[key]["open_count"] += 1
            elif comp.status in (ComplaintStatus.RESOLVED, ComplaintStatus.DISMISSED):
                buckets[key]["resolved_count"] += 1
        result = [
            {
                "category": cat,
                "total_count": counts["total_count"],
                "open_count": counts["open_count"],
                "resolved_count": counts["resolved_count"],
            }
            for cat, counts in buckets.items()
        ]
        result.sort(key=lambda item: (-item["open_count"], -item["total_count"], item["category"]))
        return result

    # ------------------------------------------------------------------
    # Region configuration
    # ------------------------------------------------------------------

    def get_region_config(self, admin: User) -> RegionConfigView:
        return self._region_config(self._require_region(admin))

    def update_region_radius(self, admin: User, *, radius_km: float) -> RegionConfigView:
        if radius_km < MIN_REGION_RADIUS_KM or radius_km > MAX_REGION_RADIUS_KM:
            raise AdminError(
                400,
                f"Region radius must be between {MIN_REGION_RADIUS_KM} km and {MAX_REGION_RADIUS_KM} km",
            )
        region = self._require_region(admin)
        old_radius = float(region.radius_km)
        new_radius = round(float(radius_km), 2)
        region.radius_km = new_radius
        self._record_audit(
            actor_id=admin.id,
            mess_id=None,
            action="region_radius_updated",
            entity_type="region",
            entity_id=region.id,
            before_state={"radius_km": old_radius},
            after_state={"radius_km": new_radius},
        )
        self._db.commit()
        self._db.refresh(region)
        return self._region_config(region)

    # ------------------------------------------------------------------
    # 5-Group Verified KPIs (ADR-0005)
    # ------------------------------------------------------------------

    def get_kpis(self, admin: User, *, now: datetime | None = None) -> dict[str, Any]:
        current_time = _ensure_utc(now or utcnow())
        cutoff_7d = current_time - timedelta(days=7)
        cutoff_30d = current_time - timedelta(days=30)
        expense_cutoff = current_time.date() - timedelta(days=30)

        scope = self._load_scope(admin)
        evals, coupons_by_mess = self._load_thalis_and_coupons(scope, now=current_time)

        # Food KPIs
        total_thalis = len(evals)
        available_thalis = sum(1 for e in evals if e.thali.is_available)
        veg_thalis = sum(1 for e in evals if e.thali.dietary_preference == DietaryPreference.VEG)
        non_veg_thalis = sum(
            1 for e in evals if e.thali.dietary_preference == DietaryPreference.NON_VEG
        )
        jain_thalis = sum(1 for e in evals if e.thali.dietary_preference == DietaryPreference.JAIN)
        avg_orig = (
            _round_money(sum((e.original_price for e in evals), Decimal("0.00")) / total_thalis)
            if total_thalis > 0
            else 0.0
        )
        avg_eff = (
            _round_money(sum((e.effective_price for e in evals), Decimal("0.00")) / total_thalis)
            if total_thalis > 0
            else 0.0
        )
        affordable_thalis = sum(1 for e in evals if e.effective_price <= AFFORDABLE_THRESHOLD_INR)
        five_plus_thalis = sum(1 for e in evals if e.verified_item_count >= 5)
        avg_items = (
            round(sum(e.verified_item_count for e in evals) / total_thalis, 2)
            if total_thalis > 0
            else 0.0
        )

        # Business KPIs
        messes = [item.mess for item in scope.mess_distances]
        total_messes = len(messes)
        open_messes = sum(1 for m in messes if m.is_open)
        inactive_messes = sum(1 for m in messes if not m.is_open)
        active_messes = sum(
            1 for m in messes if m.is_open and m.verification_status == VerificationStatus.APPROVED
        )
        verified_messes = sum(1 for m in messes if m.is_verified)
        pending_messes = sum(
            1 for m in messes if m.verification_status == VerificationStatus.PENDING
        )
        rejected_messes = sum(
            1 for m in messes if m.verification_status == VerificationStatus.REJECTED
        )

        orders = (
            list(
                self._db.scalars(select(Order).where(Order.mess_id.in_(scope.mess_ids))).all()
            )
            if scope.mess_ids
            else []
        )
        total_orders = len(orders)
        completed_orders = sum(1 for o in orders if o.status == OrderStatus.COMPLETED)
        cancelled_orders = sum(1 for o in orders if o.status == OrderStatus.CANCELLED)
        total_gmv = _round_money(
            sum(
                (Decimal(str(o.final_price)) for o in orders if o.status != OrderStatus.CANCELLED),
                Decimal("0.00"),
            )
        )

        active_subs = (
            self._db.scalar(
                select(func.count(Subscription.id)).where(
                    Subscription.mess_id.in_(scope.mess_ids),
                    Subscription.status == SubscriptionStatus.ACTIVE,
                )
            )
            or 0
            if scope.mess_ids
            else 0
        )
        expenses_30d = (
            self._db.scalar(
                select(func.coalesce(func.sum(DailyExpense.amount), 0)).where(
                    DailyExpense.mess_id.in_(scope.mess_ids),
                    DailyExpense.expense_date >= expense_cutoff,
                )
            )
            if scope.mess_ids
            else Decimal("0.00")
        )

        # Offer KPIs
        all_coupons = [c for lst in coupons_by_mess.values() for c in lst]
        active_coupons = [
            c
            for c in all_coupons
            if self._pricing.is_available_for_display(coupon_spec_from_model(c), now=current_time)
        ]
        messes_with_offers = len({c.mess_id for c in active_coupons})
        redemptions = (
            list(
                self._db.scalars(
                    select(CouponRedemption).where(
                        CouponRedemption.coupon_id.in_([c.id for c in all_coupons])
                    )
                ).all()
            )
            if all_coupons
            else []
        )
        total_discount = sum(
            (Decimal(str(r.discount_amount)) for r in redemptions), Decimal("0.00")
        )
        avg_discount = (
            _round_money(total_discount / len(redemptions)) if redemptions else 0.0
        )

        # Activity KPIs
        visits = (
            list(
                self._db.scalars(
                    select(VerifiedVisit).where(VerifiedVisit.mess_id.in_(scope.mess_ids))
                ).all()
            )
            if scope.mess_ids
            else []
        )
        reviews = (
            list(
                self._db.scalars(
                    select(VerifiedReview).where(VerifiedReview.mess_id.in_(scope.mess_ids))
                ).all()
            )
            if scope.mess_ids
            else []
        )
        orders_7d = sum(1 for o in orders if _ensure_utc(o.created_at) >= cutoff_7d)
        orders_30d = sum(1 for o in orders if _ensure_utc(o.created_at) >= cutoff_30d)
        visits_30d = sum(1 for v in visits if _ensure_utc(v.verified_at) >= cutoff_30d)

        active_customer_ids: set[int] = set()
        for o in orders:
            if _ensure_utc(o.created_at) >= cutoff_30d:
                active_customer_ids.add(o.customer_id)
        for v in visits:
            if _ensure_utc(v.verified_at) >= cutoff_30d:
                active_customer_ids.add(v.customer_id)
        for r in reviews:
            if _ensure_utc(r.created_at) >= cutoff_30d:
                active_customer_ids.add(r.customer_id)

        fav_count = (
            self._db.scalar(
                select(func.count(Favourite.id)).where(Favourite.mess_id.in_(scope.mess_ids))
            )
            or 0
            if scope.mess_ids
            else 0
        )
        pending_proposals = (
            self._db.scalar(
                select(func.count(PendingChangeProposal.id)).where(
                    PendingChangeProposal.mess_id.in_(scope.mess_ids),
                    PendingChangeProposal.status == ProposalStatus.PENDING,
                )
            )
            or 0
            if scope.mess_ids
            else 0
        )

        # Quality KPIs
        review_count = len(reviews)
        avg_overall = (
            round(sum(r.overall for r in reviews) / review_count, 2) if review_count else 0.0
        )
        avg_taste = (
            round(sum(r.taste for r in reviews) / review_count, 2) if review_count else 0.0
        )
        avg_hygiene = (
            round(sum(r.hygiene for r in reviews) / review_count, 2) if review_count else 0.0
        )
        avg_quantity = (
            round(sum(r.quantity for r in reviews) / review_count, 2) if review_count else 0.0
        )
        avg_afford = (
            round(sum(r.affordability for r in reviews) / review_count, 2) if review_count else 0.0
        )

        complaints = (
            list(
                self._db.scalars(
                    select(Complaint).where(Complaint.mess_id.in_(scope.mess_ids))
                ).all()
            )
            if scope.mess_ids
            else []
        )
        open_c = sum(1 for c in complaints if c.status == ComplaintStatus.OPEN)
        inv_c = sum(1 for c in complaints if c.status == ComplaintStatus.INVESTIGATING)
        res_c = sum(1 for c in complaints if c.status == ComplaintStatus.RESOLVED)
        dis_c = sum(1 for c in complaints if c.status == ComplaintStatus.DISMISSED)
        total_c = len(complaints)
        resolution_rate = (
            round(((res_c + dis_c) / total_c) * 100.0, 1) if total_c > 0 else 0.0
        )

        return {
            "region": self._region_dict(scope.region),
            "food": {
                "total_thalis": total_thalis,
                "available_thalis": available_thalis,
                "veg_thali_count": veg_thalis,
                "non_veg_thali_count": non_veg_thalis,
                "jain_thali_count": jain_thalis,
                "avg_original_price": avg_orig,
                "avg_effective_price": avg_eff,
                "affordable_thali_count": affordable_thalis,
                "verified_5_plus_item_thali_count": five_plus_thalis,
                "avg_verified_items_per_thali": avg_items,
            },
            "business": {
                "total_messes": total_messes,
                "active_messes": active_messes,
                "open_messes": open_messes,
                "inactive_messes": inactive_messes,
                "verified_messes": verified_messes,
                "pending_verification_messes": pending_messes,
                "rejected_messes": rejected_messes,
                "total_orders": total_orders,
                "completed_orders": completed_orders,
                "cancelled_orders": cancelled_orders,
                "total_gmv": total_gmv,
                "active_subscriptions": int(active_subs),
                "total_expenses_30d": _round_money(expenses_30d or 0),
            },
            "offer": {
                "total_coupons": len(all_coupons),
                "active_coupons": len(active_coupons),
                "expired_or_exhausted_coupons": len(all_coupons) - len(active_coupons),
                "total_coupon_redemptions": len(redemptions),
                "total_discount_given": _round_money(total_discount),
                "avg_discount_per_redemption": avg_discount,
                "messes_with_active_offers": messes_with_offers,
            },
            "activity": {
                "orders_last_7d": orders_7d,
                "orders_last_30d": orders_30d,
                "verified_visits_total": len(visits),
                "verified_visits_last_30d": visits_30d,
                "active_customers_30d": len(active_customer_ids),
                "active_favourites_count": int(fav_count),
                "pending_change_proposals": int(pending_proposals),
            },
            "quality": {
                "total_verified_reviews": review_count,
                "avg_overall_rating": avg_overall,
                "avg_taste": avg_taste,
                "avg_hygiene": avg_hygiene,
                "avg_quantity": avg_quantity,
                "avg_affordability": avg_afford,
                "total_complaints": total_c,
                "open_complaints": open_c,
                "investigating_complaints": inv_c,
                "resolved_complaints": res_c,
                "dismissed_complaints": dis_c,
                "complaint_resolution_rate": resolution_rate,
                "complaints_by_category": self._count_complaints_by_category(complaints),
            },
        }

    # ------------------------------------------------------------------
    # Messes & Verification
    # ------------------------------------------------------------------

    def _build_mess_records(
        self,
        scope: _ScopedContext,
        *,
        now: datetime,
    ) -> list[dict[str, Any]]:
        if not scope.mess_ids:
            return []
        evals, coupons_by_mess = self._load_thalis_and_coupons(scope, now=now)
        evals_by_mess: dict[int, list[_ThaliEvaluation]] = defaultdict(list)
        for ev in evals:
            evals_by_mess[ev.mess.id].append(ev)

        owner_ids = {item.mess.owner_id for item in scope.mess_distances}
        owners = {
            u.id: u
            for u in self._db.scalars(select(User).where(User.id.in_(owner_ids))).all()
        }

        order_counts = {
            int(mid): int(cnt)
            for mid, cnt in self._db.execute(
                select(Order.mess_id, func.count(Order.id))
                .where(
                    Order.mess_id.in_(scope.mess_ids),
                    Order.status != OrderStatus.CANCELLED,
                )
                .group_by(Order.mess_id)
            ).all()
        }
        visit_counts = {
            int(mid): int(cnt)
            for mid, cnt in self._db.execute(
                select(VerifiedVisit.mess_id, func.count(VerifiedVisit.id))
                .where(VerifiedVisit.mess_id.in_(scope.mess_ids))
                .group_by(VerifiedVisit.mess_id)
            ).all()
        }
        review_stats = {
            int(mid): (int(cnt), round(float(avg_r), 2))
            for mid, cnt, avg_r in self._db.execute(
                select(
                    VerifiedReview.mess_id,
                    func.count(VerifiedReview.id),
                    func.avg(VerifiedReview.overall),
                )
                .where(VerifiedReview.mess_id.in_(scope.mess_ids))
                .group_by(VerifiedReview.mess_id)
            ).all()
        }
        open_complaints = {
            int(mid): int(cnt)
            for mid, cnt in self._db.execute(
                select(Complaint.mess_id, func.count(Complaint.id))
                .where(
                    Complaint.mess_id.in_(scope.mess_ids),
                    Complaint.status.in_([ComplaintStatus.OPEN, ComplaintStatus.INVESTIGATING]),
                )
                .group_by(Complaint.mess_id)
            ).all()
        }

        records: list[dict[str, Any]] = []
        for item in scope.mess_distances:
            m = item.mess
            m_evals = evals_by_mess.get(m.id, [])
            lowest_orig = (
                _round_money(min(e.original_price for e in m_evals)) if m_evals else None
            )
            lowest_eff = (
                _round_money(min(e.effective_price for e in m_evals)) if m_evals else None
            )
            veg_count = sum(
                1 for e in m_evals if e.thali.dietary_preference == DietaryPreference.VEG
            )
            affordable_veg_count = sum(
                1
                for e in m_evals
                if e.thali.dietary_preference == DietaryPreference.VEG
                and e.effective_price <= AFFORDABLE_THRESHOLD_INR
                and e.thali.is_available
            )
            active_coupon_count = sum(
                1
                for c in coupons_by_mess.get(m.id, [])
                if self._pricing.is_available_for_display(coupon_spec_from_model(c), now=now)
            )
            r_count, r_avg = review_stats.get(m.id, (0, 0.0))
            o_count = order_counts.get(m.id, 0)
            v_count = visit_counts.get(m.id, 0)
            owner = owners.get(m.owner_id)
            records.append(
                {
                    "id": m.id,
                    "slug": m.slug,
                    "name": m.name,
                    "locality": m.locality,
                    "address": m.address,
                    "lat": m.lat,
                    "lng": m.lng,
                    "distance_km": item.distance_km,
                    "owner_id": m.owner_id,
                    "owner_name": owner.full_name if owner else "Unknown",
                    "owner_email": owner.email if owner else "",
                    "phone": m.phone,
                    "is_open": m.is_open,
                    "is_verified": m.is_verified,
                    "verification_status": m.verification_status.value,
                    "thali_count": len(m_evals),
                    "veg_thali_count": veg_count,
                    "affordable_veg_thali_count": affordable_veg_count,
                    "lowest_original_price": lowest_orig,
                    "lowest_effective_price": lowest_eff,
                    "active_coupon_count": active_coupon_count,
                    "avg_rating": r_avg,
                    "review_count": r_count,
                    "order_count": o_count,
                    "visit_count": v_count,
                    "open_complaint_count": open_complaints.get(m.id, 0),
                    "created_at": _ensure_utc(m.created_at).isoformat(),
                }
            )
        return records

    def list_messes(
        self,
        admin: User,
        *,
        verification_status: VerificationStatus | None = None,
        is_open: bool | None = None,
        search: str | None = None,
        now: datetime | None = None,
    ) -> list[dict[str, Any]]:
        scope = self._load_scope(admin)
        records = self._build_mess_records(scope, now=_ensure_utc(now or utcnow()))
        if verification_status is not None:
            records = [
                r for r in records if r["verification_status"] == verification_status.value
            ]
        if is_open is not None:
            records = [r for r in records if r["is_open"] is is_open]
        if search and search.strip():
            term = search.strip().lower()
            records = [
                r
                for r in records
                if term in r["name"].lower()
                or term in r["locality"].lower()
                or term in r["owner_name"].lower()
            ]
        return records

    def verify_mess(
        self,
        admin: User,
        *,
        mess_id: int,
        status: VerificationStatus,
        notes: str | None = None,
    ) -> dict[str, Any]:
        if status not in (VerificationStatus.APPROVED, VerificationStatus.REJECTED):
            raise AdminError(400, "Verification status must be 'approved' or 'rejected'")
        scope = self._load_scope(admin)
        mess = self._db.get(Mess, mess_id)
        if mess is None:
            raise AdminError(404, "Mess not found")
        if mess.id not in scope.mess_by_id:
            raise AdminError(403, "Mess is outside your assigned Region radius")

        before = {
            "verification_status": mess.verification_status.value,
            "is_verified": mess.is_verified,
        }
        mess.verification_status = status
        mess.is_verified = status == VerificationStatus.APPROVED
        after = {
            "verification_status": mess.verification_status.value,
            "is_verified": mess.is_verified,
        }
        clean_notes = notes.strip() if notes and notes.strip() else None
        if clean_notes:
            after["notes"] = clean_notes

        action = (
            "mess_verification_approved"
            if status == VerificationStatus.APPROVED
            else "mess_verification_rejected"
        )
        self._record_audit(
            actor_id=admin.id,
            mess_id=mess.id,
            action=action,
            entity_type="mess",
            entity_id=mess.id,
            before_state=before,
            after_state=after,
        )

        outcome_label = "approved" if status == VerificationStatus.APPROVED else "rejected"
        body = f"Your Mess '{mess.name}' verification was {outcome_label} by Regional Admin."
        if clean_notes:
            body = f"{body} Notes: {clean_notes}"
        self._db.add(
            Notification(
                user_id=mess.owner_id,
                notification_type="verification",
                title=f"Mess verification {outcome_label}: {mess.name}",
                body=body,
                is_read=False,
            )
        )
        self._db.commit()
        self._db.refresh(mess)
        bump_discovery_cache(self._cache)

        return {
            "mess_id": mess.id,
            "name": mess.name,
            "verification_status": mess.verification_status.value,
            "is_verified": mess.is_verified,
            "notes": clean_notes,
            "updated_at": utcnow().isoformat(),
        }

    # ------------------------------------------------------------------
    # Interactive Map & Underserved Areas
    # ------------------------------------------------------------------

    def get_map_data(self, admin: User, *, now: datetime | None = None) -> dict[str, Any]:
        current_time = _ensure_utc(now or utcnow())
        scope = self._load_scope(admin)
        records = self._build_mess_records(scope, now=current_time)

        map_messes: list[dict[str, Any]] = []
        locality_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)

        for r in records:
            demand_score = r["order_count"] + r["visit_count"]
            is_highly_rated = r["review_count"] > 0 and r["avg_rating"] >= HIGHLY_RATED_THRESHOLD
            is_affordable = (
                r["lowest_effective_price"] is not None
                and r["lowest_effective_price"] <= float(AFFORDABLE_THRESHOLD_INR)
            )
            entry = {
                **r,
                "demand_score": demand_score,
                "is_highly_rated": is_highly_rated,
                "is_affordable": is_affordable,
                "has_active_offer": r["active_coupon_count"] > 0,
            }
            map_messes.append(entry)
            locality_groups[r["locality"]].append(entry)

        # Affordable zones & demand density by locality
        affordable_zones: list[dict[str, Any]] = []
        demand_density: list[dict[str, Any]] = []
        underserved_areas: list[dict[str, Any]] = []

        max_demand = max(
            (sum(m["demand_score"] for m in group) for group in locality_groups.values()),
            default=0,
        )

        for loc_name, group in sorted(locality_groups.items()):
            avg_lat = round(sum(m["lat"] for m in group) / len(group), 5)
            avg_lng = round(sum(m["lng"] for m in group) / len(group), 5)
            total_orders = sum(m["order_count"] for m in group)
            total_visits = sum(m["visit_count"] for m in group)
            total_demand = total_orders + total_visits
            active_count = sum(1 for m in group if m["is_open"] and m["is_verified"])
            affordable_veg = sum(m["affordable_veg_thali_count"] for m in group)

            active_prices = [
                m["lowest_effective_price"]
                for m in group
                if m["is_open"] and m["is_verified"] and m["lowest_effective_price"] is not None
            ]
            avg_eff = round(sum(active_prices) / len(active_prices), 2) if active_prices else 0.0

            if active_prices and avg_eff <= float(AFFORDABLE_THRESHOLD_INR):
                affordable_zones.append(
                    {
                        "locality": loc_name,
                        "lat": avg_lat,
                        "lng": avg_lng,
                        "mess_count": len(group),
                        "active_mess_count": active_count,
                        "avg_effective_price": avg_eff,
                    }
                )

            intensity = round(total_demand / max_demand, 2) if max_demand > 0 else 0.0
            demand_density.append(
                {
                    "locality": loc_name,
                    "lat": avg_lat,
                    "lng": avg_lng,
                    "mess_count": len(group),
                    "order_count": total_orders,
                    "visit_count": total_visits,
                    "demand_score": total_demand,
                    "demand_intensity": intensity,
                }
            )

            reasons: list[str] = []
            if active_count == 0:
                reasons.append("No active verified messes currently open")
            elif active_count < 2 and total_demand >= 2:
                reasons.append("High demand relative to active verified messes")
            if affordable_veg == 0:
                reasons.append("No affordable Vegetarian Thali (≤ ₹90 effective)")
            if reasons:
                underserved_areas.append(
                    {
                        "locality": loc_name,
                        "lat": avg_lat,
                        "lng": avg_lng,
                        "active_mess_count": active_count,
                        "affordable_veg_thali_count": affordable_veg,
                        "demand_count": total_demand,
                        "severity": "high" if active_count == 0 else "medium",
                        "reason": "; ".join(reasons),
                    }
                )

        # Also surface known SUPPORTED_LOCALITIES inside the region radius with 0 messes
        present_lower = {name.lower() for name in locality_groups.keys()}
        for loc_name, lat, lng in SUPPORTED_LOCALITIES:
            if loc_name.lower() in present_lower:
                continue
            dist = haversine_distance_km(
                scope.region.center_lat, scope.region.center_lng, lat, lng
            )
            if dist <= scope.region.radius_km:
                underserved_areas.append(
                    {
                        "locality": loc_name,
                        "lat": lat,
                        "lng": lng,
                        "active_mess_count": 0,
                        "affordable_veg_thali_count": 0,
                        "demand_count": 0,
                        "severity": "high",
                        "reason": "No registered messes within this locality inside the region",
                    }
                )

        return {
            "region": self._region_dict(scope.region),
            "messes": map_messes,
            "affordable_zones": affordable_zones,
            "demand_density": demand_density,
            "underserved_areas": underserved_areas,
        }

    # ------------------------------------------------------------------
    # Price & Coupon Monitor
    # ------------------------------------------------------------------

    def get_pricing_monitor(self, admin: User, *, now: datetime | None = None) -> dict[str, Any]:
        current_time = _ensure_utc(now or utcnow())
        scope = self._load_scope(admin)
        evals, coupons_by_mess = self._load_thalis_and_coupons(scope, now=current_time)

        thali_rows = [
            {
                "thali_id": e.thali.id,
                "thali_name": e.thali.name,
                "mess_id": e.mess.id,
                "mess_name": e.mess.name,
                "locality": e.mess.locality,
                "dietary_preference": e.thali.dietary_preference.value,
                "original_price": _round_money(e.original_price),
                "effective_price": _round_money(e.effective_price),
                "discount_amount": _round_money(e.discount_amount),
                "applied_coupon_code": e.applied_coupon_code,
                "rejected_coupon_count": e.rejected_coupon_count,
                "verified_item_count": e.verified_item_count,
                "is_available": e.thali.is_available,
                "is_affordable": e.effective_price <= AFFORDABLE_THRESHOLD_INR,
            }
            for e in evals
        ]
        thali_rows.sort(key=lambda r: (r["effective_price"], r["mess_name"]))

        coupon_rows: list[dict[str, Any]] = []
        for mid, c_list in coupons_by_mess.items():
            mess = scope.mess_by_id[mid]
            for c in c_list:
                is_eligible = self._pricing.is_available_for_display(
                    coupon_spec_from_model(c), now=current_time
                )
                expires = _ensure_utc(c.expires_at)
                utilization = (
                    round((c.usage_count / c.usage_limit) * 100.0, 1)
                    if c.usage_limit > 0
                    else 100.0
                )
                if not c.is_active:
                    flag = "inactive"
                elif expires <= current_time:
                    flag = "expired"
                elif c.usage_count >= c.usage_limit:
                    flag = "exhausted"
                elif (
                    c.discount_type == DiscountType.PERCENT
                    and Decimal(str(c.discount_value)) >= HIGH_DISCOUNT_THRESHOLD_PCT
                ):
                    flag = "high_discount"
                elif utilization >= 80.0:
                    flag = "near_limit"
                else:
                    flag = "active"
                coupon_rows.append(
                    {
                        "id": c.id,
                        "mess_id": mess.id,
                        "mess_name": mess.name,
                        "code": c.code,
                        "title": c.title,
                        "discount_type": c.discount_type.value,
                        "discount_value": _round_money(c.discount_value),
                        "max_discount_cap": (
                            _round_money(c.max_discount_cap)
                            if c.max_discount_cap is not None
                            else None
                        ),
                        "min_order_value": _round_money(c.min_order_value),
                        "usage_count": c.usage_count,
                        "usage_limit": c.usage_limit,
                        "per_customer_limit": c.per_customer_limit,
                        "utilization_pct": utilization,
                        "expires_at": expires.isoformat(),
                        "is_active": c.is_active,
                        "is_eligible_now": is_eligible,
                        "status_flag": flag,
                    }
                )
        coupon_rows.sort(key=lambda r: (not r["is_eligible_now"], r["mess_name"], r["code"]))

        recent_changes = self._iter_price_changes(scope, limit=30)

        return {
            "region": self._region_dict(scope.region),
            "thalis": thali_rows,
            "coupons": coupon_rows,
            "recent_price_changes": recent_changes,
        }

    # ------------------------------------------------------------------
    # Complaints Investigation Workflow
    # ------------------------------------------------------------------

    def _serialize_complaint(
        self,
        comp: Complaint,
        mess: Mess,
        customer: User | None,
    ) -> dict[str, Any]:
        return {
            "id": comp.id,
            "mess_id": mess.id,
            "mess_name": mess.name,
            "mess_locality": mess.locality,
            "customer_id": comp.customer_id,
            "customer_name": customer.full_name if customer else "Customer",
            "category": comp.category,
            "description": comp.description,
            "status": comp.status.value,
            "owner_response": comp.owner_response,
            "admin_notes": comp.admin_notes,
            "created_at": _ensure_utc(comp.created_at).isoformat(),
            "resolved_at": (
                _ensure_utc(comp.resolved_at).isoformat() if comp.resolved_at else None
            ),
        }

    def list_complaints(
        self,
        admin: User,
        *,
        status: ComplaintStatus | None = None,
        category: str | None = None,
        mess_id: int | None = None,
    ) -> list[dict[str, Any]]:
        scope = self._load_scope(admin)
        if not scope.mess_ids:
            return []
        stmt = select(Complaint).where(Complaint.mess_id.in_(scope.mess_ids))
        if status is not None:
            stmt = stmt.where(Complaint.status == status)
        if category and category.strip():
            stmt = stmt.where(func.lower(Complaint.category) == category.strip().lower())
        if mess_id is not None:
            if mess_id not in scope.mess_by_id:
                raise AdminError(403, "Mess is outside your assigned Region radius")
            stmt = stmt.where(Complaint.mess_id == mess_id)
        complaints = list(self._db.scalars(stmt.order_by(Complaint.created_at.desc())).all())
        customer_ids = {c.customer_id for c in complaints}
        customers = (
            {
                u.id: u
                for u in self._db.scalars(select(User).where(User.id.in_(customer_ids))).all()
            }
            if customer_ids
            else {}
        )
        return [
            self._serialize_complaint(c, scope.mess_by_id[c.mess_id], customers.get(c.customer_id))
            for c in complaints
        ]

    def update_complaint(
        self,
        admin: User,
        *,
        complaint_id: int,
        status: ComplaintStatus,
        admin_notes: str | None = None,
    ) -> dict[str, Any]:
        scope = self._load_scope(admin)
        comp = self._db.get(Complaint, complaint_id)
        if comp is None:
            raise AdminError(404, "Complaint not found")
        mess = scope.mess_by_id.get(comp.mess_id)
        if mess is None:
            raise AdminError(403, "Complaint is outside your assigned Region radius")

        before = {"status": comp.status.value, "admin_notes": comp.admin_notes}
        comp.status = status
        if admin_notes is not None:
            comp.admin_notes = admin_notes.strip() or None
        if status in (ComplaintStatus.RESOLVED, ComplaintStatus.DISMISSED):
            comp.resolved_at = utcnow()
        else:
            comp.resolved_at = None

        after = {"status": comp.status.value, "admin_notes": comp.admin_notes}
        self._record_audit(
            actor_id=admin.id,
            mess_id=mess.id,
            action="complaint_status_updated",
            entity_type="complaint",
            entity_id=comp.id,
            before_state=before,
            after_state=after,
        )

        note_suffix = f" Admin notes: {comp.admin_notes}" if comp.admin_notes else ""
        self._db.add(
            Notification(
                user_id=comp.customer_id,
                notification_type="complaint",
                title=f"Complaint update for {mess.name}",
                body=f"Your complaint is now '{status.value}'.{note_suffix}",
                is_read=False,
            )
        )
        self._db.add(
            Notification(
                user_id=mess.owner_id,
                notification_type="complaint",
                title=f"Regional Admin updated complaint #{comp.id}",
                body=f"Complaint ({comp.category}) status changed to '{status.value}'.{note_suffix}",
                is_read=False,
            )
        )
        self._db.commit()
        self._db.refresh(comp)
        customer = self._db.get(User, comp.customer_id)
        return self._serialize_complaint(comp, mess, customer)

    # ------------------------------------------------------------------
    # Owner Notification Broadcast
    # ------------------------------------------------------------------

    def broadcast_owner_notification(
        self,
        admin: User,
        *,
        title: str,
        body: str,
        notification_type: str = "admin_broadcast",
        owner_ids: list[int] | None = None,
        verified_only: bool = False,
    ) -> dict[str, Any]:
        clean_title = title.strip()
        clean_body = body.strip()
        if not clean_title or not clean_body:
            raise AdminError(400, "Broadcast title and message body are required")

        scope = self._load_scope(admin)
        eligible_owner_ids = {
            item.mess.owner_id
            for item in scope.mess_distances
            if (not verified_only or item.mess.is_verified)
        }
        if owner_ids:
            eligible_owner_ids = eligible_owner_ids.intersection(set(owner_ids))
        if not eligible_owner_ids:
            raise AdminError(400, "No eligible Mess Owners found inside your assigned Region")

        sorted_ids = sorted(eligible_owner_ids)
        created_at = utcnow()
        for oid in sorted_ids:
            self._db.add(
                Notification(
                    user_id=oid,
                    notification_type=notification_type.strip() or "admin_broadcast",
                    title=clean_title,
                    body=clean_body,
                    is_read=False,
                    created_at=created_at,
                )
            )
        self._record_audit(
            actor_id=admin.id,
            mess_id=None,
            action="admin_owner_broadcast",
            entity_type="notification",
            entity_id=f"region-{scope.region.id}",
            before_state={},
            after_state={
                "title": clean_title,
                "recipients_count": len(sorted_ids),
                "owner_ids": sorted_ids,
                "verified_only": verified_only,
            },
        )
        self._db.commit()
        return {
            "recipients_count": len(sorted_ids),
            "notified_owner_ids": sorted_ids,
            "notification_type": notification_type.strip() or "admin_broadcast",
            "title": clean_title,
            "created_at": created_at.isoformat(),
        }

    # ------------------------------------------------------------------
    # Anomaly Detection
    # ------------------------------------------------------------------

    def get_anomalies(self, admin: User, *, now: datetime | None = None) -> dict[str, Any]:
        current_time = _ensure_utc(now or utcnow())
        scope = self._load_scope(admin)
        anomalies: list[dict[str, Any]] = []

        complaints = (
            list(
                self._db.scalars(
                    select(Complaint).where(Complaint.mess_id.in_(scope.mess_ids))
                ).all()
            )
            if scope.mess_ids
            else []
        )
        categories = self._count_complaints_by_category(complaints)

        if scope.mess_ids:
            anomalies.extend(self._detect_price_anomalies(scope, now=current_time))
            anomalies.extend(self._detect_review_anomalies(scope, now=current_time))
            anomalies.extend(self._detect_coupon_anomalies(scope, now=current_time))
            anomalies.extend(self._detect_complaint_anomalies(scope, complaints))

        severity_order = {"high": 0, "medium": 1, "low": 2}
        anomalies.sort(
            key=lambda a: (severity_order.get(a["severity"], 3), a["detected_at"]),
        )
        by_type = dict(Counter(a["alert_type"] for a in anomalies))
        return {
            "region": self._region_dict(scope.region),
            "summary": {
                "total": len(anomalies),
                "high": sum(1 for a in anomalies if a["severity"] == "high"),
                "medium": sum(1 for a in anomalies if a["severity"] == "medium"),
                "low": sum(1 for a in anomalies if a["severity"] == "low"),
                "by_type": by_type,
            },
            "anomalies": anomalies,
            "complaint_categories": categories,
        }

    def _detect_price_anomalies(
        self, scope: _ScopedContext, *, now: datetime
    ) -> list[dict[str, Any]]:
        cutoff = now - timedelta(days=PRICE_ANOMALY_WINDOW_DAYS)
        alerts: list[dict[str, Any]] = []
        for change in self._iter_price_changes(scope, since=cutoff):
            pct = change["change_pct"]
            if abs(pct) < PRICE_SWING_THRESHOLD_PCT:
                continue
            direction = "spike" if pct > 0 else "drop"
            alerts.append(
                {
                    "id": f"price-{change['audit_log_id']}",
                    "alert_type": "price_spike" if pct > 0 else "price_drop",
                    "severity": "high" if abs(pct) >= HIGH_PRICE_SWING_PCT else "medium",
                    "mess_id": change["mess_id"],
                    "mess_name": change["mess_name"],
                    "category": "pricing",
                    "title": f"Unusual price {direction} at {change['mess_name']}",
                    "description": (
                        f"{change['thali_name']} changed from ₹{change['old_price']:.0f} "
                        f"to ₹{change['new_price']:.0f} ({pct:+.1f}%)."
                    ),
                    "detected_at": change["created_at"],
                    "evidence": {
                        "audit_log_id": change["audit_log_id"],
                        "thali_name": change["thali_name"],
                        "old_price": change["old_price"],
                        "new_price": change["new_price"],
                        "change_pct": pct,
                    },
                }
            )
        return alerts

    def _detect_review_anomalies(
        self, scope: _ScopedContext, *, now: datetime
    ) -> list[dict[str, Any]]:
        alerts: list[dict[str, Any]] = []
        reviews = list(
            self._db.scalars(
                select(VerifiedReview).where(VerifiedReview.mess_id.in_(scope.mess_ids))
            ).all()
        )
        burst_cutoff = now - timedelta(hours=REVIEW_BURST_WINDOW_HOURS)
        recent_by_mess: dict[int, list[VerifiedReview]] = defaultdict(list)
        by_comment: dict[tuple[int, str], list[VerifiedReview]] = defaultdict(list)

        for r in reviews:
            if _ensure_utc(r.created_at) >= burst_cutoff:
                recent_by_mess[r.mess_id].append(r)
            norm = _normalize_comment(r.comment or "")
            if len(norm) >= DUPLICATE_REVIEW_MIN_LEN:
                by_comment[(r.mess_id, norm)].append(r)

        for mid, burst in recent_by_mess.items():
            if len(burst) >= REVIEW_BURST_MIN_COUNT:
                mess = scope.mess_by_id[mid]
                latest = max(_ensure_utc(r.created_at) for r in burst)
                alerts.append(
                    {
                        "id": f"review-burst-{mid}",
                        "alert_type": "review_burst",
                        "severity": "high" if len(burst) >= 5 else "medium",
                        "mess_id": mess.id,
                        "mess_name": mess.name,
                        "category": "reviews",
                        "title": f"Review burst detected at {mess.name}",
                        "description": (
                            f"{len(burst)} Verified Reviews submitted within the last "
                            f"{REVIEW_BURST_WINDOW_HOURS} hours."
                        ),
                        "detected_at": latest.isoformat(),
                        "evidence": {
                            "review_count_24h": len(burst),
                            "review_ids": [r.id for r in burst],
                        },
                    }
                )

        for (mid, norm_text), dupes in by_comment.items():
            if len(dupes) < 2:
                continue
            first = dupes[0]
            mess = scope.mess_by_id[mid]
            latest = max(_ensure_utc(r.created_at) for r in dupes)
            alerts.append(
                {
                    "id": f"dup-review-{mid}-{first.id}",
                    "alert_type": "duplicate_review",
                    "severity": "medium",
                    "mess_id": mess.id,
                    "mess_name": mess.name,
                    "category": "reviews",
                    "title": f"Duplicate review text detected at {mess.name}",
                    "description": (
                        f"{len(dupes)} Verified Reviews share identical normalized comment text."
                    ),
                    "detected_at": latest.isoformat(),
                    "evidence": {
                        "duplicate_count": len(dupes),
                        "sample_comment": norm_text[:120],
                        "review_ids": [r.id for r in dupes],
                    },
                }
            )
        return alerts

    def _detect_coupon_anomalies(
        self, scope: _ScopedContext, *, now: datetime
    ) -> list[dict[str, Any]]:
        alerts: list[dict[str, Any]] = []
        coupons = list(
            self._db.scalars(select(Coupon).where(Coupon.mess_id.in_(scope.mess_ids))).all()
        )
        if not coupons:
            return alerts
        coupon_by_id = {c.id: c for c in coupons}
        redemptions = list(
            self._db.scalars(
                select(CouponRedemption).where(
                    CouponRedemption.coupon_id.in_(list(coupon_by_id.keys()))
                )
            ).all()
        )

        # Over usage limit check
        for c in coupons:
            mess = scope.mess_by_id[c.mess_id]
            if c.usage_count > c.usage_limit:
                alerts.append(
                    {
                        "id": f"coupon-overlimit-{c.id}",
                        "alert_type": "coupon_abuse",
                        "severity": "high",
                        "mess_id": mess.id,
                        "mess_name": mess.name,
                        "category": "offers",
                        "title": f"Coupon {c.code} exceeded usage limit",
                        "description": (
                            f"Recorded {c.usage_count} uses against configured limit {c.usage_limit}."
                        ),
                        "detected_at": now.isoformat(),
                        "evidence": {
                            "coupon_code": c.code,
                            "usage_count": c.usage_count,
                            "usage_limit": c.usage_limit,
                        },
                    }
                )
            if (
                c.discount_type == DiscountType.PERCENT
                and Decimal(str(c.discount_value)) >= HIGH_DISCOUNT_THRESHOLD_PCT
            ):
                alerts.append(
                    {
                        "id": f"coupon-discount-{c.id}",
                        "alert_type": "coupon_abuse",
                        "severity": "medium",
                        "mess_id": mess.id,
                        "mess_name": mess.name,
                        "category": "offers",
                        "title": f"Unusually high discount on {c.code}",
                        "description": (
                            f"Coupon offers {float(c.discount_value):.0f}% off at {mess.name}."
                        ),
                        "detected_at": now.isoformat(),
                        "evidence": {
                            "coupon_code": c.code,
                            "discount_value": float(c.discount_value),
                        },
                    }
                )

        # Per-customer abuse check
        per_pair: dict[tuple[int, int], list[CouponRedemption]] = defaultdict(list)
        for red in redemptions:
            per_pair[(red.coupon_id, red.user_id)].append(red)

        for (cid, uid), reds in per_pair.items():
            coupon = coupon_by_id[cid]
            mess = scope.mess_by_id[coupon.mess_id]
            if coupon.per_customer_limit > 0 and len(reds) > coupon.per_customer_limit:
                latest = max(_ensure_utc(r.redeemed_at) for r in reds)
                alerts.append(
                    {
                        "id": f"coupon-cust-{cid}-{uid}",
                        "alert_type": "coupon_abuse",
                        "severity": "high",
                        "mess_id": mess.id,
                        "mess_name": mess.name,
                        "category": "offers",
                        "title": f"Suspected coupon abuse on {coupon.code}",
                        "description": (
                            f"Customer #{uid} redeemed {coupon.code} {len(reds)} times "
                            f"(limit {coupon.per_customer_limit})."
                        ),
                        "detected_at": latest.isoformat(),
                        "evidence": {
                            "coupon_code": coupon.code,
                            "customer_id": uid,
                            "redemption_count": len(reds),
                            "per_customer_limit": coupon.per_customer_limit,
                        },
                    }
                )
        return alerts

    def _detect_complaint_anomalies(
        self, scope: _ScopedContext, complaints: list[Complaint]
    ) -> list[dict[str, Any]]:
        alerts: list[dict[str, Any]] = []
        active_by_mess: dict[int, list[Complaint]] = defaultdict(list)
        for comp in complaints:
            if comp.status in (ComplaintStatus.OPEN, ComplaintStatus.INVESTIGATING):
                active_by_mess[comp.mess_id].append(comp)

        for mid, items in active_by_mess.items():
            mess = scope.mess_by_id[mid]
            hygiene_items = [c for c in items if c.category.strip().lower() == "hygiene"]
            if len(items) >= COMPLAINT_CLUSTER_MIN_OPEN or hygiene_items:
                latest = max(_ensure_utc(c.created_at) for c in items)
                severity = "high" if hygiene_items or len(items) >= 3 else "medium"
                reason = (
                    f"{len(hygiene_items)} open hygiene complaint(s)"
                    if hygiene_items
                    else f"{len(items)} open complaints awaiting resolution"
                )
                alerts.append(
                    {
                        "id": f"complaint-cluster-{mid}",
                        "alert_type": "complaint_cluster",
                        "severity": severity,
                        "mess_id": mess.id,
                        "mess_name": mess.name,
                        "category": "hygiene" if hygiene_items else items[0].category.lower(),
                        "title": f"Complaint attention needed at {mess.name}",
                        "description": f"{mess.name} has {reason}.",
                        "detected_at": latest.isoformat(),
                        "evidence": {
                            "open_complaint_count": len(items),
                            "hygiene_count": len(hygiene_items),
                            "categories": sorted({c.category.lower() for c in items}),
                        },
                    }
                )
        return alerts

    # ------------------------------------------------------------------
    # Report Export (JSON & CSV)
    # ------------------------------------------------------------------

    def export_report(
        self,
        admin: User,
        *,
        fmt: Literal["json", "csv"] = "json",
        now: datetime | None = None,
    ) -> tuple[bytes, str, str]:
        current_time = _ensure_utc(now or utcnow())
        kpis = self.get_kpis(admin, now=current_time)
        map_data = self.get_map_data(admin, now=current_time)
        complaints = self.list_complaints(admin)
        anomalies = self.get_anomalies(admin, now=current_time)

        region_slug = _slugify(kpis["region"]["name"])

        if fmt == "json":
            payload = {
                "generated_at": current_time.isoformat(),
                "region": kpis["region"],
                "kpis": {
                    "food": kpis["food"],
                    "business": kpis["business"],
                    "offer": kpis["offer"],
                    "activity": kpis["activity"],
                    "quality": kpis["quality"],
                },
                "messes": map_data["messes"],
                "underserved_areas": map_data["underserved_areas"],
                "complaints": complaints,
                "anomalies": anomalies["anomalies"],
            }
            content = json.dumps(payload, indent=2).encode("utf-8")
            return content, "application/json", f"nearbite-region-report-{region_slug}.json"

        anomaly_counts = Counter(
            a["mess_id"] for a in anomalies["anomalies"] if a.get("mess_id") is not None
        )
        buffer = io.StringIO()
        fieldnames = [
            "region_name",
            "radius_km",
            "region_avg_effective_price",
            "region_total_gmv",
            "region_active_coupons",
            "region_avg_rating",
            "region_open_complaints",
            "region_underserved_count",
            "mess_id",
            "mess_name",
            "locality",
            "distance_km",
            "is_open",
            "verification_status",
            "is_verified",
            "thali_count",
            "veg_thali_count",
            "lowest_original_price",
            "lowest_effective_price",
            "active_coupon_count",
            "avg_rating",
            "review_count",
            "order_count",
            "visit_count",
            "open_complaint_count",
            "anomaly_count",
        ]
        writer = csv.DictWriter(buffer, fieldnames=fieldnames)
        writer.writeheader()
        for m in map_data["messes"]:
            row_values = {
                "region_name": kpis["region"]["name"],
                "radius_km": kpis["region"]["radius_km"],
                "region_avg_effective_price": kpis["food"]["avg_effective_price"],
                "region_total_gmv": kpis["business"]["total_gmv"],
                "region_active_coupons": kpis["offer"]["active_coupons"],
                "region_avg_rating": kpis["quality"]["avg_overall_rating"],
                "region_open_complaints": (
                    kpis["quality"]["open_complaints"]
                    + kpis["quality"]["investigating_complaints"]
                ),
                "region_underserved_count": len(map_data["underserved_areas"]),
                "mess_id": m["id"],
                "mess_name": m["name"],
                "locality": m["locality"],
                "distance_km": m["distance_km"],
                "is_open": m["is_open"],
                "verification_status": m["verification_status"],
                "is_verified": m["is_verified"],
                "thali_count": m["thali_count"],
                "veg_thali_count": m["veg_thali_count"],
                "lowest_original_price": (
                    m["lowest_original_price"]
                    if m["lowest_original_price"] is not None
                    else ""
                ),
                "lowest_effective_price": (
                    m["lowest_effective_price"]
                    if m["lowest_effective_price"] is not None
                    else ""
                ),
                "active_coupon_count": m["active_coupon_count"],
                "avg_rating": m["avg_rating"],
                "review_count": m["review_count"],
                "order_count": m["order_count"],
                "visit_count": m["visit_count"],
                "open_complaint_count": m["open_complaint_count"],
                "anomaly_count": anomaly_counts.get(m["id"], 0),
            }
            writer.writerow({k: _csv_safe(v) for k, v in row_values.items()})
        return (
            buffer.getvalue().encode("utf-8"),
            "text/csv; charset=utf-8",
            f"nearbite-region-report-{region_slug}.csv",
        )
