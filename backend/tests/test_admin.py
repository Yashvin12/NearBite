"""Integration and domain tests for the Regional Admin Portal (#6)."""

from __future__ import annotations

import csv
import io
import json
import secrets
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import create_access_token, hash_password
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
    MenuItem,
    Mess,
    Notification,
    Order,
    OrderStatus,
    PaymentStatus,
    PendingChangeProposal,
    ProposalSourceType,
    ProposalStatus,
    Region,
    Subscription,
    SubscriptionPlan,
    SubscriptionStatus,
    Thali,
    ThaliItem,
    User,
    UserRole,
    VerificationStatus,
    VerifiedReview,
    VerifiedVisit,
)

# Pune Central region center
CENTER_LAT = 18.5167
CENTER_LNG = 73.8415


def _make_user(
    db: Session,
    *,
    email: str,
    phone: str,
    role: UserRole,
    full_name: str | None = None,
    region_id: int | None = None,
) -> User:
    user = User(
        full_name=full_name or f"Test {role.value}",
        email=email,
        phone=phone,
        password_hash=hash_password("Password123!"),
        role=role,
        dietary_preference=DietaryPreference.VEG,
        region_id=region_id,
        is_verified=True,
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user


def _auth_headers(settings: Settings, user: User) -> dict[str, str]:
    token = create_access_token(
        subject=str(user.id),
        role=user.role.value,
        secret_key=settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
        expires_minutes=settings.jwt_expire_minutes,
    )
    return {"Authorization": f"Bearer {token}"}


def _make_mess_with_thali(
    db: Session,
    *,
    slug: str,
    name: str,
    owner: User,
    region: Region,
    locality: str,
    lat: float,
    lng: float,
    dietary: DietaryPreference = DietaryPreference.VEG,
    original_price: Decimal = Decimal("100.00"),
    item_count: int = 5,
    is_open: bool = True,
    is_verified: bool = True,
    verification_status: VerificationStatus = VerificationStatus.APPROVED,
) -> tuple[Mess, Thali]:
    mess = Mess(
        slug=slug,
        owner_id=owner.id,
        region_id=region.id,
        name=name,
        locality=locality,
        address=f"{locality}, Pune",
        lat=lat,
        lng=lng,
        phone="+919823000999",
        timings="8:00 AM - 9:30 PM",
        closes_at="9:30 PM",
        meal_plan="Daily / Monthly",
        about=f"About {name}",
        is_open=is_open,
        is_verified=is_verified,
        verification_status=verification_status,
        qr_token_secret=secrets.token_hex(16),
    )
    db.add(mess)
    db.flush()

    thali = Thali(
        mess_id=mess.id,
        name=f"{name} Thali",
        dietary_preference=dietary,
        original_price=original_price,
        is_available=True,
        is_signature=True,
    )
    db.add(thali)
    db.flush()

    for idx in range(item_count):
        mi = MenuItem(
            mess_id=mess.id,
            name=f"Item {idx + 1}",
            dietary_preference=dietary,
            is_available=True,
        )
        db.add(mi)
        db.flush()
        db.add(ThaliItem(thali_id=thali.id, menu_item_id=mi.id))

    return mess, thali


@pytest.fixture()
def admin_world(db_session: Session) -> dict[str, object]:
    """Create a deterministic regional fixture with in-region and out-of-region messes."""
    now = datetime.now(timezone.utc)
    today = date.today()

    region = Region(
        name="Pune Central",
        center_lat=CENTER_LAT,
        center_lng=CENTER_LNG,
        radius_km=20.0,
    )
    far_region = Region(
        name="Lonavala Region",
        center_lat=18.7557,
        center_lng=73.4091,
        radius_km=15.0,
    )
    db_session.add_all([region, far_region])
    db_session.flush()

    admin = _make_user(
        db_session,
        email="admin@pune.dev",
        phone="+919000000001",
        role=UserRole.ADMIN,
        full_name="Regional Admin",
        region_id=region.id,
    )
    unassigned_admin = _make_user(
        db_session,
        email="unassigned@pune.dev",
        phone="+919000000002",
        role=UserRole.ADMIN,
        region_id=None,
    )
    owner_a = _make_user(
        db_session,
        email="ownera@pune.dev",
        phone="+919000000011",
        role=UserRole.OWNER,
        full_name="Owner A",
    )
    owner_b = _make_user(
        db_session,
        email="ownerb@pune.dev",
        phone="+919000000012",
        role=UserRole.OWNER,
        full_name="Owner B",
    )
    owner_far = _make_user(
        db_session,
        email="ownerfar@pune.dev",
        phone="+919000000013",
        role=UserRole.OWNER,
        full_name="Owner Far",
    )
    c1 = _make_user(
        db_session, email="c1@pune.dev", phone="+919000000021", role=UserRole.CUSTOMER, full_name="Diner 1"
    )
    c2 = _make_user(
        db_session, email="c2@pune.dev", phone="+919000000022", role=UserRole.CUSTOMER, full_name="Diner 2"
    )
    c3 = _make_user(
        db_session, email="c3@pune.dev", phone="+919000000023", role=UserRole.CUSTOMER, full_name="Diner 3"
    )

    # Mess 1 (In-region, Deccan ~0.3 km): Veg ₹100 with ₹20 active coupon -> ₹80 effective, 6 items
    mess_a, thali_a = _make_mess_with_thali(
        db_session,
        slug="mess-a",
        name="Aai Kitchen",
        owner=owner_a,
        region=region,
        locality="Deccan",
        lat=18.5142,
        lng=73.8439,
        dietary=DietaryPreference.VEG,
        original_price=Decimal("100.00"),
        item_count=6,
        is_open=True,
        is_verified=True,
        verification_status=VerificationStatus.APPROVED,
    )
    # Mess 2 (In-region, Kothrud ~3.7 km): Jain ₹80, no active coupon, 5 items, pending verification, closed
    mess_b, thali_b = _make_mess_with_thali(
        db_session,
        slug="mess-b",
        name="Jain Rasoi",
        owner=owner_b,
        region=region,
        locality="Kothrud",
        lat=18.5074,
        lng=73.8077,
        dietary=DietaryPreference.JAIN,
        original_price=Decimal("80.00"),
        item_count=5,
        is_open=False,
        is_verified=False,
        verification_status=VerificationStatus.PENDING,
    )
    # Mess 3 (OUTSIDE 20 km radius ~53 km away, even though assigned to SAME region_id!)
    mess_out_same_region, thali_out_same = _make_mess_with_thali(
        db_session,
        slug="mess-far-same",
        name="Lonavala Misal",
        owner=owner_far,
        region=region,
        locality="Lonavala",
        lat=18.7557,
        lng=73.4091,
        dietary=DietaryPreference.VEG,
        original_price=Decimal("250.00"),
        item_count=2,
        is_open=True,
        is_verified=False,
        verification_status=VerificationStatus.PENDING,
    )
    # Mess 4 (OUTSIDE 20 km radius, different region)
    mess_out_other, _ = _make_mess_with_thali(
        db_session,
        slug="mess-far-other",
        name="Khandala Dhaba",
        owner=owner_far,
        region=far_region,
        locality="Khandala",
        lat=18.7610,
        lng=73.3720,
        dietary=DietaryPreference.NON_VEG,
        original_price=Decimal("300.00"),
        item_count=3,
    )

    # Coupons inside region: 1 active, 1 expired
    coupon_active = Coupon(
        mess_id=mess_a.id,
        code="SAVE20",
        title="Rs 20 off",
        discount_type=DiscountType.FLAT,
        discount_value=Decimal("20.00"),
        min_order_value=Decimal("80.00"),
        applicable_categories=["veg"],
        expires_at=now + timedelta(days=30),
        usage_count=2,
        usage_limit=50,
        per_customer_limit=1,
        is_active=True,
    )
    coupon_expired = Coupon(
        mess_id=mess_b.id,
        code="OLD10",
        title="Expired",
        discount_type=DiscountType.FLAT,
        discount_value=Decimal("10.00"),
        min_order_value=Decimal("50.00"),
        applicable_categories=["jain"],
        expires_at=now - timedelta(days=5),
        usage_count=5,
        usage_limit=50,
        per_customer_limit=1,
        is_active=True,
    )
    # Coupon outside region (must be excluded from KPIs & anomalies)
    coupon_far = Coupon(
        mess_id=mess_out_same_region.id,
        code="FAR90",
        title="Far coupon",
        discount_type=DiscountType.PERCENT,
        discount_value=Decimal("90.00"),
        min_order_value=Decimal("10.00"),
        applicable_categories=["veg"],
        expires_at=now + timedelta(days=30),
        usage_count=99,
        usage_limit=5,
        per_customer_limit=1,
        is_active=True,
    )
    db_session.add_all([coupon_active, coupon_expired, coupon_far])
    db_session.flush()

    # Orders: 2 completed in-region (₹80 + ₹80 = ₹160 GMV), 1 cancelled in-region (₹100), 1 far (₹250)
    o1 = Order(
        customer_id=c1.id,
        mess_id=mess_a.id,
        thali_id=thali_a.id,
        coupon_id=coupon_active.id,
        original_price=Decimal("100.00"),
        discount_amount=Decimal("20.00"),
        fee_amount=Decimal("0.00"),
        final_price=Decimal("80.00"),
        status=OrderStatus.COMPLETED,
        payment_status=PaymentStatus.PAID,
        created_at=now - timedelta(days=2),
    )
    o2 = Order(
        customer_id=c2.id,
        mess_id=mess_b.id,
        thali_id=thali_b.id,
        original_price=Decimal("80.00"),
        discount_amount=Decimal("0.00"),
        fee_amount=Decimal("0.00"),
        final_price=Decimal("80.00"),
        status=OrderStatus.COMPLETED,
        payment_status=PaymentStatus.PAID,
        created_at=now - timedelta(days=10),
    )
    o3 = Order(
        customer_id=c3.id,
        mess_id=mess_a.id,
        thali_id=thali_a.id,
        original_price=Decimal("100.00"),
        discount_amount=Decimal("0.00"),
        fee_amount=Decimal("0.00"),
        final_price=Decimal("100.00"),
        status=OrderStatus.CANCELLED,
        payment_status=PaymentStatus.REFUNDED,
        created_at=now - timedelta(days=1),
    )
    o_far = Order(
        customer_id=c1.id,
        mess_id=mess_out_same_region.id,
        thali_id=thali_out_same.id,
        original_price=Decimal("250.00"),
        discount_amount=Decimal("0.00"),
        fee_amount=Decimal("0.00"),
        final_price=Decimal("250.00"),
        status=OrderStatus.COMPLETED,
        payment_status=PaymentStatus.PAID,
        created_at=now - timedelta(days=1),
    )
    db_session.add_all([o1, o2, o3, o_far])
    db_session.flush()

    # Coupon redemptions: c1 redeemed SAVE20 twice (exceeds per_customer_limit=1 -> anomaly!)
    db_session.add_all(
        [
            CouponRedemption(
                coupon_id=coupon_active.id,
                user_id=c1.id,
                order_id=o1.id,
                discount_amount=Decimal("20.00"),
                redeemed_at=now - timedelta(hours=3),
            ),
            CouponRedemption(
                coupon_id=coupon_active.id,
                user_id=c1.id,
                order_id=o1.id,
                discount_amount=Decimal("20.00"),
                redeemed_at=now - timedelta(hours=1),
            ),
        ]
    )

    # Visits: 1 in-region, 1 out-of-region
    db_session.add_all(
        [
            VerifiedVisit(
                customer_id=c1.id,
                mess_id=mess_a.id,
                qr_token_hash="hash1",
                verified_at=now - timedelta(days=1),
            ),
            VerifiedVisit(
                customer_id=c2.id,
                mess_id=mess_out_same_region.id,
                qr_token_hash="hash2",
                verified_at=now - timedelta(days=1),
            ),
        ]
    )

    # Reviews in-region: 3 reviews at mess_a within 24h (review burst!) + 2 duplicate comments
    db_session.add_all(
        [
            VerifiedReview(
                customer_id=c1.id,
                mess_id=mess_a.id,
                order_id=o1.id,
                taste=5,
                hygiene=5,
                quantity=5,
                affordability=5,
                overall=5.0,
                comment="Amazing food best mess in town",
                created_at=now - timedelta(hours=6),
            ),
            VerifiedReview(
                customer_id=c2.id,
                mess_id=mess_a.id,
                taste=4,
                hygiene=4,
                quantity=4,
                affordability=4,
                overall=4.0,
                comment="Amazing food best mess in town!",
                created_at=now - timedelta(hours=4),
            ),
            VerifiedReview(
                customer_id=c3.id,
                mess_id=mess_a.id,
                taste=3,
                hygiene=3,
                quantity=3,
                affordability=3,
                overall=3.0,
                comment="Decent meal for the price",
                created_at=now - timedelta(hours=2),
            ),
            # Out of region review (must be excluded)
            VerifiedReview(
                customer_id=c1.id,
                mess_id=mess_out_same_region.id,
                taste=1,
                hygiene=1,
                quantity=1,
                affordability=1,
                overall=1.0,
                comment="Far away bad review",
                created_at=now - timedelta(hours=1),
            ),
        ]
    )

    # Subscriptions, favourites, expenses, proposals
    db_session.add(
        Subscription(
            customer_id=c1.id,
            mess_id=mess_a.id,
            thali_id=thali_a.id,
            plan_type=SubscriptionPlan.MONTHLY,
            status=SubscriptionStatus.ACTIVE,
            start_date=today - timedelta(days=5),
            end_date=today + timedelta(days=25),
            price_per_cycle=Decimal("2400.00"),
        )
    )
    db_session.add(Favourite(customer_id=c1.id, mess_id=mess_a.id))
    db_session.add(
        DailyExpense(
            mess_id=mess_a.id,
            category="groceries",
            amount=Decimal("500.00"),
            note="Dal and rice",
            expense_date=today,
        )
    )
    db_session.add(
        PendingChangeProposal(
            mess_id=mess_a.id,
            owner_id=owner_a.id,
            source_type=ProposalSourceType.TEXT,
            raw_command="Change price",
            detected_action="set_thali_price",
            status=ProposalStatus.PENDING,
        )
    )

    # Complaints: 1 open hygiene at mess_a, 1 resolved quantity at mess_b, 1 open far away
    comp_open = Complaint(
        customer_id=c1.id,
        mess_id=mess_a.id,
        category="hygiene",
        description="Water dispenser looked dirty during lunch.",
        status=ComplaintStatus.OPEN,
    )
    comp_resolved = Complaint(
        customer_id=c2.id,
        mess_id=mess_b.id,
        category="quantity",
        description="Less rice served yesterday.",
        status=ComplaintStatus.RESOLVED,
        resolved_at=now - timedelta(hours=5),
    )
    comp_far = Complaint(
        customer_id=c1.id,
        mess_id=mess_out_same_region.id,
        category="pricing",
        description="Far away overcharge.",
        status=ComplaintStatus.OPEN,
    )
    db_session.add_all([comp_open, comp_resolved, comp_far])
    db_session.flush()

    # AuditLog price spike >= 25% inside region (80 -> 110 = +37.5%), and tiny change (90 -> 95 = +5.6%)
    # plus a massive spike outside region (must be ignored!)
    db_session.add_all(
        [
            AuditLog(
                actor_id=owner_a.id,
                mess_id=mess_a.id,
                action="thali_updated",
                entity_type="thali",
                entity_id=str(thali_a.id),
                before_state_json={"name": "Aai Kitchen Thali", "original_price": 80.0},
                after_state_json={"name": "Aai Kitchen Thali", "original_price": 110.0},
                created_at=now - timedelta(hours=8),
            ),
            AuditLog(
                actor_id=owner_b.id,
                mess_id=mess_b.id,
                action="thali_updated",
                entity_type="thali",
                entity_id=str(thali_b.id),
                before_state_json={"name": "Jain Rasoi Thali", "original_price": 90.0},
                after_state_json={"name": "Jain Rasoi Thali", "original_price": 95.0},
                created_at=now - timedelta(hours=7),
            ),
            AuditLog(
                actor_id=owner_far.id,
                mess_id=mess_out_same_region.id,
                action="thali_updated",
                entity_type="thali",
                entity_id=str(thali_out_same.id),
                before_state_json={"name": "Lonavala Misal Thali", "original_price": 100.0},
                after_state_json={"name": "Lonavala Misal Thali", "original_price": 250.0},
                created_at=now - timedelta(hours=2),
            ),
        ]
    )
    db_session.commit()

    return {
        "region": region,
        "admin": admin,
        "unassigned_admin": unassigned_admin,
        "owner_a": owner_a,
        "owner_b": owner_b,
        "owner_far": owner_far,
        "c1": c1,
        "c2": c2,
        "c3": c3,
        "mess_a": mess_a,
        "mess_b": mess_b,
        "mess_out_same": mess_out_same_region,
        "mess_out_other": mess_out_other,
        "comp_open": comp_open,
        "comp_resolved": comp_resolved,
        "comp_far": comp_far,
    }


def test_admin_routes_enforce_rbac_and_region_assignment(
    client: TestClient, test_settings: Settings, admin_world: dict[str, object]
) -> None:
    assert client.get("/api/admin/kpis").status_code == 401
    assert client.get("/api/admin/messes").status_code == 401
    assert client.get("/api/admin/anomalies").status_code == 401

    c_hdr = _auth_headers(test_settings, admin_world["c1"])  # type: ignore[arg-type]
    o_hdr = _auth_headers(test_settings, admin_world["owner_a"])  # type: ignore[arg-type]
    assert client.get("/api/admin/kpis", headers=c_hdr).status_code == 403
    assert client.get("/api/admin/kpis", headers=o_hdr).status_code == 403

    unassigned_hdr = _auth_headers(test_settings, admin_world["unassigned_admin"])  # type: ignore[arg-type]
    res = client.get("/api/admin/kpis", headers=unassigned_hdr)
    assert res.status_code == 400
    assert "Region" in res.json()["detail"]


def test_admin_kpis_strictly_scope_to_radius_and_compute_all_five_groups(
    client: TestClient, test_settings: Settings, admin_world: dict[str, object]
) -> None:
    a_hdr = _auth_headers(test_settings, admin_world["admin"])  # type: ignore[arg-type]
    res = client.get("/api/admin/kpis", headers=a_hdr)
    assert res.status_code == 200
    body = res.json()

    assert body["region"]["name"] == "Pune Central"
    assert body["region"]["radius_km"] == 20.0

    # Food KPIs: mess_a (₹100 orig -> ₹80 eff via SAVE20, 6 items, veg) & mess_b (₹80 orig -> ₹80 eff, 5 items, jain)
    food = body["food"]
    assert food["total_thalis"] == 2
    assert food["available_thalis"] == 2
    assert food["veg_thali_count"] == 1
    assert food["non_veg_thali_count"] == 0
    assert food["jain_thali_count"] == 1
    assert food["avg_original_price"] == 90.0
    assert food["avg_effective_price"] == 80.0
    assert food["affordable_thali_count"] == 2
    assert food["verified_5_plus_item_thali_count"] == 2
    assert food["avg_verified_items_per_thali"] == 5.5

    # Business KPIs: 2 messes in radius (out-of-region messes excluded!)
    biz = body["business"]
    assert biz["total_messes"] == 2
    assert biz["active_messes"] == 1
    assert biz["open_messes"] == 1
    assert biz["inactive_messes"] == 1
    assert biz["verified_messes"] == 1
    assert biz["pending_verification_messes"] == 1
    assert biz["rejected_messes"] == 0
    assert biz["total_orders"] == 3
    assert biz["completed_orders"] == 2
    assert biz["cancelled_orders"] == 1
    assert biz["total_gmv"] == 160.0
    assert biz["active_subscriptions"] == 1
    assert biz["total_expenses_30d"] == 500.0

    # Offer KPIs: 2 coupons (1 active, 1 expired); 2 redemptions totalling ₹40
    offer = body["offer"]
    assert offer["total_coupons"] == 2
    assert offer["active_coupons"] == 1
    assert offer["expired_or_exhausted_coupons"] == 1
    assert offer["total_coupon_redemptions"] == 2
    assert offer["total_discount_given"] == 40.0
    assert offer["avg_discount_per_redemption"] == 20.0
    assert offer["messes_with_active_offers"] == 1

    # Activity KPIs
    activity = body["activity"]
    assert activity["orders_last_7d"] == 2
    assert activity["orders_last_30d"] == 3
    assert activity["verified_visits_total"] == 1
    assert activity["verified_visits_last_30d"] == 1
    assert activity["active_customers_30d"] == 3
    assert activity["active_favourites_count"] == 1
    assert activity["pending_change_proposals"] == 1

    # Quality KPIs: reviews (5, 4, 3) -> mean 4.0; complaints 1 open, 1 resolved -> 50.0%
    quality = body["quality"]
    assert quality["total_verified_reviews"] == 3
    assert quality["avg_overall_rating"] == 4.0
    assert quality["avg_taste"] == 4.0
    assert quality["avg_hygiene"] == 4.0
    assert quality["avg_quantity"] == 4.0
    assert quality["avg_affordability"] == 4.0
    assert quality["total_complaints"] == 2
    assert quality["open_complaints"] == 1
    assert quality["investigating_complaints"] == 0
    assert quality["resolved_complaints"] == 1
    assert quality["dismissed_complaints"] == 0
    assert quality["complaint_resolution_rate"] == 50.0

    # Portal summary agrees with radius scoping (excludes Lonavala mess even though same region_id)
    summary = client.get("/api/admin/summary", headers=a_hdr).json()
    assert summary["mess_count"] == 2
    assert summary["open_complaint_count"] == 1


def test_admin_can_update_region_radius_and_records_audit_log(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
    admin_world: dict[str, object],
) -> None:
    a_hdr = _auth_headers(test_settings, admin_world["admin"])  # type: ignore[arg-type]

    # Shrinking radius to 2 km keeps only Deccan mess_a (~0.3 km) and excludes Kothrud mess_b (~3.7 km)
    patch_res = client.patch("/api/admin/region", json={"radius_km": 2.0}, headers=a_hdr)
    assert patch_res.status_code == 200
    assert patch_res.json()["radius_km"] == 2.0

    messes = client.get("/api/admin/messes", headers=a_hdr).json()
    assert [m["slug"] for m in messes] == ["mess-a"]

    log = db_session.scalar(
        select(AuditLog).where(AuditLog.action == "region_radius_updated")
    )
    assert log is not None
    assert log.before_state_json["radius_km"] == 20.0
    assert log.after_state_json["radius_km"] == 2.0


def test_admin_mess_verification_transitions_and_blocks_out_of_region(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
    admin_world: dict[str, object],
) -> None:
    a_hdr = _auth_headers(test_settings, admin_world["admin"])  # type: ignore[arg-type]
    mess_b: Mess = admin_world["mess_b"]  # type: ignore[assignment]
    mess_out: Mess = admin_world["mess_out_same"]  # type: ignore[assignment]
    owner_b: User = admin_world["owner_b"]  # type: ignore[assignment]

    # Out-of-region mess blocked
    far_res = client.post(
        f"/api/admin/messes/{mess_out.id}/verify",
        json={"status": "approved", "notes": "Should fail"},
        headers=a_hdr,
    )
    assert far_res.status_code == 403

    # Approve in-region pending mess
    approve_res = client.post(
        f"/api/admin/messes/{mess_b.id}/verify",
        json={"status": "approved", "notes": "Kitchen inspection passed"},
        headers=a_hdr,
    )
    assert approve_res.status_code == 200
    approved = approve_res.json()
    assert approved["verification_status"] == "approved"
    assert approved["is_verified"] is True

    # Reject same mess
    reject_res = client.post(
        f"/api/admin/messes/{mess_b.id}/verify",
        json={"status": "rejected", "notes": "Missing hygiene certificate"},
        headers=a_hdr,
    )
    assert reject_res.status_code == 200
    rejected = reject_res.json()
    assert rejected["verification_status"] == "rejected"
    assert rejected["is_verified"] is False

    logs = db_session.scalars(
        select(AuditLog).where(
            AuditLog.mess_id == mess_b.id,
            AuditLog.action.in_(["mess_verification_approved", "mess_verification_rejected"]),
        )
    ).all()
    assert len(logs) == 2

    owner_notifs = db_session.scalars(
        select(Notification).where(Notification.user_id == owner_b.id)
    ).all()
    assert len(owner_notifs) == 2


def test_admin_map_data_and_underserved_areas(
    client: TestClient, test_settings: Settings, admin_world: dict[str, object]
) -> None:
    a_hdr = _auth_headers(test_settings, admin_world["admin"])  # type: ignore[arg-type]
    res = client.get("/api/admin/map", headers=a_hdr)
    assert res.status_code == 200
    data = res.json()

    slugs = sorted(m["slug"] for m in data["messes"])
    assert slugs == ["mess-a", "mess-b"]

    mess_a = next(m for m in data["messes"] if m["slug"] == "mess-a")
    assert mess_a["is_highly_rated"] is True
    assert mess_a["is_affordable"] is True
    assert mess_a["lowest_effective_price"] == 80.0
    assert mess_a["active_coupon_count"] == 1

    # Affordable zones only include localities with active verified affordable messes (Deccan yes, Kothrud no)
    zone_names = {z["locality"] for z in data["affordable_zones"]}
    assert "Deccan" in zone_names
    assert "Kothrud" not in zone_names

    # Demand density contains Deccan with 2 non-cancelled? Actually 1 completed + 1 cancelled + 1 visit
    demand_by_loc = {d["locality"]: d for d in data["demand_density"]}
    assert "Deccan" in demand_by_loc
    assert demand_by_loc["Deccan"]["order_count"] == 1

    # Underserved areas surface localities inside Pune Central lacking active/affordable veg messes
    underserved_locs = {u["locality"] for u in data["underserved_areas"]}
    assert "Kothrud" in underserved_locs  # 0 active open messes
    assert "Viman Nagar" in underserved_locs  # 0 messes inside 20 km radius


def test_admin_pricing_monitor_and_complaint_workflow(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
    admin_world: dict[str, object],
) -> None:
    a_hdr = _auth_headers(test_settings, admin_world["admin"])  # type: ignore[arg-type]
    comp_open: Complaint = admin_world["comp_open"]  # type: ignore[assignment]
    comp_far: Complaint = admin_world["comp_far"]  # type: ignore[assignment]
    c1: User = admin_world["c1"]  # type: ignore[assignment]
    owner_a: User = admin_world["owner_a"]  # type: ignore[assignment]

    # Pricing monitor excludes far coupon and computes effective price
    monitor = client.get("/api/admin/pricing-monitor", headers=a_hdr)
    assert monitor.status_code == 200
    mdata = monitor.json()
    coupon_codes = {c["code"] for c in mdata["coupons"]}
    assert coupon_codes == {"SAVE20", "OLD10"}
    assert len(mdata["recent_price_changes"]) == 2

    # Complaints list excludes far complaint
    comps = client.get("/api/admin/complaints", headers=a_hdr).json()
    assert len(comps) == 2

    # Updating out-of-region complaint is blocked
    far_patch = client.patch(
        f"/api/admin/complaints/{comp_far.id}",
        json={"status": "resolved", "admin_notes": "nope"},
        headers=a_hdr,
    )
    assert far_patch.status_code == 403

    # Investigate then resolve open complaint
    inv_res = client.patch(
        f"/api/admin/complaints/{comp_open.id}",
        json={"status": "investigating", "admin_notes": "Requested kitchen photos"},
        headers=a_hdr,
    )
    assert inv_res.status_code == 200
    assert inv_res.json()["status"] == "investigating"
    assert inv_res.json()["resolved_at"] is None

    done_res = client.patch(
        f"/api/admin/complaints/{comp_open.id}",
        json={"status": "resolved", "admin_notes": "Water dispenser replaced"},
        headers=a_hdr,
    )
    assert done_res.status_code == 200
    assert done_res.json()["status"] == "resolved"
    assert done_res.json()["resolved_at"] is not None

    audit_count = db_session.scalars(
        select(AuditLog).where(
            AuditLog.action == "complaint_status_updated",
            AuditLog.entity_id == str(comp_open.id),
        )
    ).all()
    assert len(audit_count) == 2

    c1_notifs = db_session.scalars(select(Notification).where(Notification.user_id == c1.id)).all()
    oa_notifs = db_session.scalars(select(Notification).where(Notification.user_id == owner_a.id)).all()
    assert len(c1_notifs) >= 1
    assert len(oa_notifs) >= 1


def test_admin_owner_broadcast_scopes_strictly_to_in_region_owners(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
    admin_world: dict[str, object],
) -> None:
    a_hdr = _auth_headers(test_settings, admin_world["admin"])  # type: ignore[arg-type]
    owner_a: User = admin_world["owner_a"]  # type: ignore[assignment]
    owner_b: User = admin_world["owner_b"]  # type: ignore[assignment]
    owner_far: User = admin_world["owner_far"]  # type: ignore[assignment]

    res = client.post(
        "/api/admin/notifications/broadcast",
        json={
            "title": "Hygiene Audit Next Week",
            "body": "Please ensure updated water quality logs.",
            "verified_only": False,
        },
        headers=a_hdr,
    )
    assert res.status_code == 200
    payload = res.json()
    assert payload["recipients_count"] == 2
    assert set(payload["notified_owner_ids"]) == {owner_a.id, owner_b.id}

    far_notifs = db_session.scalars(
        select(Notification).where(Notification.user_id == owner_far.id)
    ).all()
    assert len(far_notifs) == 0

    # verified_only hits only owner_a
    res_verified = client.post(
        "/api/admin/notifications/broadcast",
        json={
            "title": "Verified Badge Renewal",
            "body": "Keep up great standards.",
            "verified_only": True,
        },
        headers=a_hdr,
    )
    assert res_verified.status_code == 200
    assert res_verified.json()["notified_owner_ids"] == [owner_a.id]


def test_admin_anomaly_detection_surfaces_price_review_coupon_and_complaints(
    client: TestClient, test_settings: Settings, admin_world: dict[str, object]
) -> None:
    a_hdr = _auth_headers(test_settings, admin_world["admin"])  # type: ignore[arg-type]
    res = client.get("/api/admin/anomalies", headers=a_hdr)
    assert res.status_code == 200
    report = res.json()

    types = {a["alert_type"] for a in report["anomalies"]}
    assert "price_spike" in types
    assert "review_burst" in types
    assert "duplicate_review" in types
    assert "coupon_abuse" in types
    assert "complaint_cluster" in types

    # Only the in-region +37.5% spike appears (neither the +5.6% change nor the Lonavala spike)
    price_alerts = [a for a in report["anomalies"] if a["alert_type"] == "price_spike"]
    assert len(price_alerts) == 1
    assert price_alerts[0]["mess_name"] == "Aai Kitchen"
    assert price_alerts[0]["evidence"]["change_pct"] == 37.5

    # Complaint categories only include in-region complaints (hygiene & quantity, NOT pricing from far mess)
    cat_map = {c["category"]: c for c in report["complaint_categories"]}
    assert set(cat_map.keys()) == {"hygiene", "quantity"}
    assert cat_map["hygiene"]["open_count"] == 1
    assert cat_map["quantity"]["resolved_count"] == 1


def test_admin_report_export_json_and_csv(
    client: TestClient, test_settings: Settings, admin_world: dict[str, object]
) -> None:
    a_hdr = _auth_headers(test_settings, admin_world["admin"])  # type: ignore[arg-type]

    json_res = client.get("/api/admin/reports/export?format=json", headers=a_hdr)
    assert json_res.status_code == 200
    assert "application/json" in json_res.headers["content-type"]
    assert "attachment;" in json_res.headers["content-disposition"]
    data = json.loads(json_res.content)
    assert data["region"]["name"] == "Pune Central"
    assert data["kpis"]["business"]["total_messes"] == 2
    assert len(data["messes"]) == 2
    assert len(data["complaints"]) == 2

    csv_res = client.get("/api/admin/reports/export?format=csv", headers=a_hdr)
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert ".csv" in csv_res.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(csv_res.content.decode("utf-8"))))
    assert len(rows) == 2
    assert {r["mess_name"] for r in rows} == {"Aai Kitchen", "Jain Rasoi"}
    aai_row = next(r for r in rows if r["mess_name"] == "Aai Kitchen")
    assert aai_row["lowest_effective_price"] == "80.0"
