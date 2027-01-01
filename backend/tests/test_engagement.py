from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import create_access_token, hash_password
from app.db.models import (
    Coupon,
    CouponRedemption,
    DietaryPreference,
    DiscountType,
    MenuItem,
    Mess,
    Notification,
    Order,
    OrderStatus,
    Region,
    SubscriptionPlan,
    Thali,
    ThaliItem,
    User,
    UserRole,
    VerificationStatus,
    VerifiedVisit,
)
from app.domain.engagement import EngagementError, EngagementService


def _auth_headers(user: User, settings: Settings) -> dict[str, str]:
    token = create_access_token(
        subject=str(user.id),
        role=user.role.value,
        secret_key=settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
        expires_minutes=settings.jwt_expire_minutes,
    )
    return {"Authorization": f"Bearer {token}"}


def _seed_engagement_world(db: Session) -> dict[str, object]:
    now = datetime.now(timezone.utc)
    region = Region(name="Pune Trust", center_lat=18.5167, center_lng=73.8415, radius_km=20.0)
    owner1 = User(
        full_name="Owner One",
        email="owner1@trust.dev",
        phone="+919822200001",
        password_hash=hash_password("Pass1234!"),
        role=UserRole.OWNER,
        is_verified=True,
    )
    owner2 = User(
        full_name="Owner Two",
        email="owner2@trust.dev",
        phone="+919822200002",
        password_hash=hash_password("Pass1234!"),
        role=UserRole.OWNER,
        is_verified=True,
    )
    cust1 = User(
        full_name="Asha Kulkarni",
        email="asha@trust.dev",
        phone="+919822200101",
        password_hash=hash_password("Pass1234!"),
        role=UserRole.CUSTOMER,
        is_verified=True,
    )
    cust2 = User(
        full_name="Rohan Deshmukh",
        email="rohan@trust.dev",
        phone="+919822200102",
        password_hash=hash_password("Pass1234!"),
        role=UserRole.CUSTOMER,
        is_verified=True,
    )
    admin = User(
        full_name="Admin One",
        email="admin@trust.dev",
        phone="+919822200999",
        password_hash=hash_password("Pass1234!"),
        role=UserRole.ADMIN,
        is_verified=True,
    )
    db.add_all([region, owner1, owner2, cust1, cust2, admin])
    db.flush()
    admin.region_id = region.id

    def make_mess(owner: User, slug: str, name: str, price: Decimal) -> tuple[Mess, Thali]:
        mess = Mess(
            slug=slug,
            owner_id=owner.id,
            region_id=region.id,
            name=name,
            locality="Deccan",
            address="Deccan Gymkhana, Pune",
            lat=18.5170,
            lng=73.8418,
            phone="+919800000010",
            timings="11:30 AM - 10:00 PM",
            closes_at="10:00 PM",
            meal_plan="Daily / Weekly / Monthly",
            about=f"Home-style meals at {name}",
            is_open=True,
            is_verified=True,
            verification_status=VerificationStatus.APPROVED,
            qr_token_secret=f"secret-{slug}",
        )
        db.add(mess)
        db.flush()

        thali = Thali(
            mess_id=mess.id,
            name=f"{name} Veg Thali",
            dietary_preference=DietaryPreference.VEG,
            original_price=price,
            is_available=True,
            is_signature=True,
        )
        db.add(thali)
        db.flush()

        for dish in ("Chapati", "Dal", "Rice", "Sabzi", "Salad"):
            mi = MenuItem(
                mess_id=mess.id,
                name=dish,
                dietary_preference=DietaryPreference.VEG,
                is_available=True,
            )
            db.add(mi)
            db.flush()
            db.add(ThaliItem(thali_id=thali.id, menu_item_id=mi.id))
        return mess, thali

    mess1, thali1 = make_mess(owner1, "saffron-kitchen", "Saffron Kitchen", Decimal("100.00"))
    mess2, thali2 = make_mess(owner2, "annapurna-bhoj", "Annapurna Bhoj", Decimal("85.00"))

    coupon_valid = Coupon(
        mess_id=mess1.id,
        code="SAVE20",
        title="₹20 off Veg Thali",
        discount_type=DiscountType.FLAT,
        discount_value=Decimal("20.00"),
        min_order_value=Decimal("80.00"),
        applicable_categories=["veg"],
        expires_at=now + timedelta(days=5),
        usage_count=0,
        usage_limit=2,
        per_customer_limit=1,
        is_active=True,
    )
    coupon_expired = Coupon(
        mess_id=mess1.id,
        code="OLD50",
        title="Expired ₹50 off",
        discount_type=DiscountType.FLAT,
        discount_value=Decimal("50.00"),
        min_order_value=Decimal("50.00"),
        applicable_categories=[],
        expires_at=now - timedelta(days=1),
        usage_count=0,
        usage_limit=10,
        per_customer_limit=1,
        is_active=True,
    )
    db.add_all([coupon_valid, coupon_expired])
    db.commit()

    return {
        "owner1": owner1,
        "owner2": owner2,
        "cust1": cust1,
        "cust2": cust2,
        "admin": admin,
        "mess1": mess1,
        "thali1": thali1,
        "mess2": mess2,
        "thali2": thali2,
        "coupon_valid": coupon_valid,
        "coupon_expired": coupon_expired,
    }


def test_order_ignores_client_tampered_price_and_atomically_redeems_coupon(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    world = _seed_engagement_world(db_session)
    cust1: User = world["cust1"]  # type: ignore[assignment]
    mess1: Mess = world["mess1"]  # type: ignore[assignment]
    thali1: Thali = world["thali1"]  # type: ignore[assignment]
    coupon_valid: Coupon = world["coupon_valid"]  # type: ignore[assignment]

    headers = _auth_headers(cust1, test_settings)

    # Attempt to tamper price/discount fields in request payload
    res = client.post(
        "/api/orders",
        headers=headers,
        json={
            "mess_id": mess1.slug,
            "thali_id": thali1.id,
            "coupon_code": "SAVE20",
            "original_price": 1.0,
            "discount_amount": 99.0,
            "final_price": 1.0,
            "fee_amount": 0.0,
        },
    )
    assert res.status_code == 201, res.text
    order = res.json()
    assert order["original_price"] == 100.0
    assert order["discount_amount"] == 20.0
    assert order["final_price"] == 80.0
    assert order["coupon_code"] == "SAVE20"
    assert order["status"] == "confirmed"

    db_session.refresh(coupon_valid)
    assert coupon_valid.usage_count == 1
    redemptions = db_session.scalars(
        select(CouponRedemption).where(CouponRedemption.coupon_id == coupon_valid.id)
    ).all()
    assert len(redemptions) == 1
    assert redemptions[0].user_id == cust1.id
    assert redemptions[0].order_id == order["id"]
    assert Decimal(str(redemptions[0].discount_amount)) == Decimal("20.00")

    # Expired coupon is explicitly rejected
    expired_res = client.post(
        "/api/orders",
        headers=headers,
        json={"mess_id": mess1.slug, "coupon_code": "OLD50"},
    )
    assert expired_res.status_code == 400
    assert "expired" in expired_res.json()["detail"].lower()

    # Reusing SAVE20 beyond per-customer limit fails cleanly
    reuse_res = client.post(
        "/api/orders",
        headers=headers,
        json={"mess_id": mess1.slug, "coupon_code": "SAVE20"},
    )
    assert reuse_res.status_code == 400
    assert "per-customer limit" in reuse_res.json()["detail"].lower()


def test_repeat_order_revalidates_pricing_and_enforces_ownership(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    world = _seed_engagement_world(db_session)
    cust1: User = world["cust1"]  # type: ignore[assignment]
    cust2: User = world["cust2"]  # type: ignore[assignment]
    mess1: Mess = world["mess1"]  # type: ignore[assignment]

    h1 = _auth_headers(cust1, test_settings)
    h2 = _auth_headers(cust2, test_settings)

    first = client.post("/api/orders", headers=h1, json={"mess_id": mess1.slug})
    assert first.status_code == 201
    first_id = first.json()["id"]
    assert first.json()["final_price"] == 80.0  # SAVE20 auto-applied

    # Another customer cannot repeat cust1's order
    forbidden = client.post(f"/api/orders/{first_id}/repeat", headers=h2)
    assert forbidden.status_code == 403

    # Cust1 repeats order: SAVE20 per-customer limit is now used up, so full ₹100 applies
    repeated = client.post(f"/api/orders/{first_id}/repeat", headers=h1)
    assert repeated.status_code == 201
    rep_data = repeated.json()
    assert rep_data["id"] != first_id
    assert rep_data["mess_slug"] == mess1.slug
    assert rep_data["original_price"] == 100.0
    assert rep_data["discount_amount"] == 0.0
    assert rep_data["final_price"] == 100.0
    assert rep_data["coupon_code"] is None

    # Customer can cancel their own confirmed order
    cancelled = client.post(f"/api/orders/{rep_data['id']}/cancel", headers=h1)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"


def test_subscription_lifecycle_and_ownership(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    world = _seed_engagement_world(db_session)
    cust1: User = world["cust1"]  # type: ignore[assignment]
    cust2: User = world["cust2"]  # type: ignore[assignment]
    mess2: Mess = world["mess2"]  # type: ignore[assignment]

    h1 = _auth_headers(cust1, test_settings)
    h2 = _auth_headers(cust2, test_settings)

    start = date(2026, 12, 1)
    weekly = client.post(
        "/api/subscriptions",
        headers=h1,
        json={
            "mess_id": mess2.slug,
            "plan_type": "weekly",
            "start_date": start.isoformat(),
            "price_per_cycle": 1.0,  # ignored tamper attempt
        },
    )
    assert weekly.status_code == 201, weekly.text
    w_data = weekly.json()
    assert w_data["plan_type"] == "weekly"
    assert w_data["status"] == "active"
    assert w_data["start_date"] == "2026-12-01"
    assert w_data["end_date"] == "2026-12-07"
    assert w_data["price_per_cycle"] == 85.0 * 7

    monthly = client.post(
        "/api/subscriptions",
        headers=h1,
        json={
            "mess_id": mess2.id,
            "plan_type": "monthly",
            "start_date": start.isoformat(),
        },
    )
    assert monthly.status_code == 201
    m_data = monthly.json()
    assert m_data["end_date"] == "2026-12-30"
    assert m_data["price_per_cycle"] == 85.0 * 30

    # List is strictly scoped to owning customer
    assert len(client.get("/api/subscriptions", headers=h1).json()) == 2
    assert len(client.get("/api/subscriptions", headers=h2).json()) == 0

    # Ownership check on cancel
    assert client.post(f"/api/subscriptions/{w_data['id']}/cancel", headers=h2).status_code == 403

    cancel_res = client.post(f"/api/subscriptions/{w_data['id']}/cancel", headers=h1)
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "cancelled"

    # Double cancel rejected
    assert client.post(f"/api/subscriptions/{w_data['id']}/cancel", headers=h1).status_code == 409

    # Subscription never multiplies a single-order coupon across 7 or 30 days
    mess1: Mess = world["mess1"]  # type: ignore[assignment]
    sub_with_coupon_mess = client.post(
        "/api/subscriptions",
        headers=h1,
        json={"mess_id": mess1.slug, "plan_type": "weekly", "start_date": start.isoformat()},
    )
    assert sub_with_coupon_mess.status_code == 201
    assert sub_with_coupon_mess.json()["price_per_cycle"] == 100.0 * 7


def test_qr_visit_token_gate_and_discovery_visit_count_increment(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    world = _seed_engagement_world(db_session)
    owner1: User = world["owner1"]  # type: ignore[assignment]
    owner2: User = world["owner2"]  # type: ignore[assignment]
    cust1: User = world["cust1"]  # type: ignore[assignment]
    mess1: Mess = world["mess1"]  # type: ignore[assignment]
    mess2: Mess = world["mess2"]  # type: ignore[assignment]

    h_owner1 = _auth_headers(owner1, test_settings)
    h_owner2 = _auth_headers(owner2, test_settings)
    h_cust1 = _auth_headers(cust1, test_settings)

    # Warm discovery cache first
    before = client.get(f"/api/messes/{mess1.slug}").json()
    assert before["visit_count"] == 0
    _ = client.get("/api/discovery?radius_km=10")

    # Customer and non-owning owner cannot mint QR tokens
    assert client.post(f"/api/messes/{mess1.slug}/qr-token", headers=h_cust1).status_code == 403
    assert client.post(f"/api/messes/{mess1.slug}/qr-token", headers=h_owner2).status_code == 403

    # Owning owner issues valid mess-bound token
    issued = client.post(f"/api/messes/{mess1.slug}/qr-token", headers=h_owner1)
    assert issued.status_code == 200, issued.text
    qr_token = issued.json()["token"]

    # Wrong mess rejected
    wrong_mess = client.post(
        "/api/visits/verify",
        headers=h_cust1,
        json={"mess_id": mess2.slug, "token": qr_token},
    )
    assert wrong_mess.status_code == 403

    # Tampered signature rejected
    bad_sig = client.post(
        "/api/visits/verify",
        headers=h_cust1,
        json={"mess_id": mess1.slug, "token": qr_token[:-2] + "ff"},
    )
    assert bad_sig.status_code == 400

    # Valid token succeeds and increments real visit_count
    verified = client.post(
        "/api/visits/verify",
        headers=h_cust1,
        json={"mess_id": mess1.slug, "token": qr_token},
    )
    assert verified.status_code == 201, verified.text
    assert verified.json()["mess_visit_count"] == 1

    # Replaying same token rejected
    replay = client.post(
        "/api/visits/verify",
        headers=h_cust1,
        json={"mess_id": mess1.slug, "token": qr_token},
    )
    assert replay.status_code == 409

    # Discovery cache invalidated and reflects updated visit_count
    after_disc = client.get("/api/discovery?radius_km=10").json()
    m1_disc = next(item for item in after_disc if item["slug"] == mess1.slug)
    assert m1_disc["visit_count"] == 1

    # Customer visit history includes real aggregated mess_visit_count (never hardcoded 0)
    visits_list = client.get("/api/visits", headers=h_cust1).json()
    assert len(visits_list) == 1
    assert visits_list[0]["mess_visit_count"] == 1

    # Expired token rejected directly at domain seam
    service = EngagementService(db_session, test_settings)
    expired_token = service.issue_qr_token(
        owner1,
        mess_identifier=mess1.slug,
        now=datetime.now(timezone.utc) - timedelta(hours=1),
    ).token
    expired_res = client.post(
        "/api/visits/verify",
        headers=h_cust1,
        json={"mess_id": mess1.slug, "token": expired_token},
    )
    assert expired_res.status_code == 400
    assert "expired" in expired_res.json()["detail"].lower()


def test_verified_review_gating_duplicate_rejection_and_rating_aggregation(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    world = _seed_engagement_world(db_session)
    owner1: User = world["owner1"]  # type: ignore[assignment]
    cust1: User = world["cust1"]  # type: ignore[assignment]
    cust2: User = world["cust2"]  # type: ignore[assignment]
    mess1: Mess = world["mess1"]  # type: ignore[assignment]

    h_owner1 = _auth_headers(owner1, test_settings)
    h_cust1 = _auth_headers(cust1, test_settings)
    h_cust2 = _auth_headers(cust2, test_settings)

    # Without order or visit -> ineligible & 403
    elig0 = client.get(f"/api/messes/{mess1.slug}/reviews/eligibility", headers=h_cust1).json()
    assert elig0["can_review"] is False
    denied0 = client.post(
        f"/api/messes/{mess1.slug}/reviews",
        headers=h_cust1,
        json={"taste": 5, "hygiene": 4, "quantity": 4, "affordability": 5, "comment": "Nope"},
    )
    assert denied0.status_code == 403

    # Confirmed (not yet completed) order still does NOT unlock review
    order_res = client.post("/api/orders", headers=h_cust1, json={"mess_id": mess1.slug})
    order_id = order_res.json()["id"]
    denied1 = client.post(
        f"/api/messes/{mess1.slug}/reviews",
        headers=h_cust1,
        json={"taste": 5, "hygiene": 4, "quantity": 4, "affordability": 5},
    )
    assert denied1.status_code == 403

    # Owner marks order completed -> unlocks review & increments order_count
    complete_res = client.post(f"/api/orders/{order_id}/complete", headers=h_owner1)
    assert complete_res.status_code == 200
    assert complete_res.json()["status"] == "completed"

    elig1 = client.get(f"/api/messes/{mess1.slug}/reviews/eligibility", headers=h_cust1).json()
    assert elig1["can_review"] is True
    assert elig1["verified_via"] == "order"

    # Client-sent 'overall' is ignored; server computes (5 + 4 + 3 + 4) / 4 = 4.0
    rev1 = client.post(
        f"/api/messes/{mess1.slug}/reviews",
        headers=h_cust1,
        json={
            "taste": 5,
            "hygiene": 4,
            "quantity": 3,
            "affordability": 4,
            "overall": 1.0,
            "comment": "Balanced home-style meal!",
        },
    )
    assert rev1.status_code == 201, rev1.text
    assert rev1.json()["overall"] == 4.0
    assert rev1.json()["verified_via"] == "order"

    # Duplicate review rejected with 409
    dup = client.post(
        f"/api/messes/{mess1.slug}/reviews",
        headers=h_cust1,
        json={"taste": 5, "hygiene": 5, "quantity": 5, "affordability": 5},
    )
    assert dup.status_code == 409

    # Cust2 unlocks review via QR verified visit
    qr_token = client.post(f"/api/messes/{mess1.slug}/qr-token", headers=h_owner1).json()["token"]
    assert (
        client.post(
            "/api/visits/verify",
            headers=h_cust2,
            json={"mess_id": mess1.slug, "token": qr_token},
        ).status_code
        == 201
    )
    rev2 = client.post(
        f"/api/messes/{mess1.slug}/reviews",
        headers=h_cust2,
        json={"taste": 5, "hygiene": 5, "quantity": 5, "affordability": 5, "comment": "Super clean"},
    )
    assert rev2.status_code == 201
    assert rev2.json()["verified_via"] == "visit"
    assert rev2.json()["overall"] == 5.0

    # Aggregated Mess ratings reflect real DB rows (avg overall = (4.0 + 5.0) / 2 = 4.5)
    detail = client.get(f"/api/messes/{mess1.slug}").json()
    assert detail["ratings"]["review_count"] == 2
    assert detail["ratings"]["overall"] == 4.5
    assert detail["ratings"]["taste"] == 5.0
    assert detail["ratings"]["hygiene"] == 4.5
    assert detail["ratings"]["quantity"] == 4.0
    assert detail["ratings"]["affordability"] == 4.5
    assert detail["order_count"] == 1
    assert detail["visit_count"] == 1

    reviews_list = client.get(f"/api/messes/{mess1.slug}/reviews").json()
    assert reviews_list["review_count"] == 2
    assert len(reviews_list["reviews"]) == 2


def test_favourites_notifications_and_complaints(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    world = _seed_engagement_world(db_session)
    cust1: User = world["cust1"]  # type: ignore[assignment]
    cust2: User = world["cust2"]  # type: ignore[assignment]
    mess1: Mess = world["mess1"]  # type: ignore[assignment]
    coupon_valid: Coupon = world["coupon_valid"]  # type: ignore[assignment]

    h1 = _auth_headers(cust1, test_settings)
    h2 = _auth_headers(cust2, test_settings)

    # Favourites toggle on / off
    fav_on = client.post(f"/api/favourites/{mess1.slug}/toggle", headers=h1)
    assert fav_on.status_code == 200
    assert fav_on.json()["is_favourite"] is True
    assert len(client.get("/api/favourites", headers=h1).json()) == 1

    # Price-drop & nearby-offer alerts notify favouriting customers
    service = EngagementService(db_session, test_settings)
    assert (
        service.notify_price_drop(
            mess1,
            thali_name="Veg Thali",
            old_price=Decimal("100.00"),
            new_price=Decimal("85.00"),
        )
        == 1
    )
    assert service.notify_nearby_offer(mess1, coupon=coupon_valid) == 1

    # Toggle off removes favourite
    fav_off = client.post(f"/api/favourites/{mess1.slug}/toggle", headers=h1)
    assert fav_off.json()["is_favourite"] is False
    assert len(client.get("/api/favourites", headers=h1).json()) == 0

    # Invalid complaint category / short description rejected
    assert (
        client.post(
            "/api/complaints",
            headers=h1,
            json={"mess_id": mess1.slug, "category": "bogus", "description": "Valid length complaint"},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/complaints",
            headers=h1,
            json={"mess_id": mess1.slug, "category": "hygiene", "description": "Short"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/complaints",
            headers=h1,
            json={"mess_id": mess1.slug, "category": "hygiene", "description": "            "},
        ).status_code
        == 400
    )

    # Valid complaint created + confirmation notification
    comp = client.post(
        "/api/complaints",
        headers=h1,
        json={
            "mess_id": mess1.slug,
            "category": "quantity",
            "description": "Only 2 chapatis served instead of promised 4 chapatis today.",
        },
    )
    assert comp.status_code == 201, comp.text
    assert comp.json()["status"] == "open"
    assert comp.json()["category"] == "quantity"
    assert len(client.get("/api/complaints", headers=h1).json()) == 1
    assert len(client.get("/api/complaints", headers=h2).json()) == 0

    # Notifications list, ownership check on mark-read, and mark-all-read
    notifs = client.get("/api/notifications", headers=h1).json()
    assert notifs["unread_count"] == 3  # price_drop + nearby_offer + complaint_submitted
    first_notif_id = notifs["items"][0]["id"]

    assert client.post(f"/api/notifications/{first_notif_id}/read", headers=h2).status_code == 403
    mark_one = client.post(f"/api/notifications/{first_notif_id}/read", headers=h1)
    assert mark_one.status_code == 200
    assert mark_one.json()["is_read"] is True
    assert client.get("/api/notifications", headers=h1).json()["unread_count"] == 2

    mark_all = client.post("/api/notifications/read-all", headers=h1)
    assert mark_all.status_code == 200
    assert mark_all.json()["updated_count"] == 2
    assert client.get("/api/notifications", headers=h1).json()["unread_count"] == 0


def test_engagement_routes_require_auth(client: TestClient) -> None:
    assert client.get("/api/orders").status_code == 401
    assert client.get("/api/subscriptions").status_code == 401
    assert client.get("/api/visits").status_code == 401
    assert client.get("/api/favourites").status_code == 401
    assert client.get("/api/notifications").status_code == 401
    assert client.get("/api/complaints").status_code == 401
