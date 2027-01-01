from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import create_access_token, hash_password
from app.db.models import (
    Complaint,
    ComplaintStatus,
    Coupon,
    CouponRedemption,
    DietaryPreference,
    DiscountType,
    MealSlotType,
    MenuItem,
    Mess,
    Order,
    OrderStatus,
    PaymentStatus,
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
    WeeklyMenuEntry,
)
from app.main import create_app

SERVICE_API_KEY = "test-n8n-service-key-secret-value-12345"


def _service_headers(key: str = SERVICE_API_KEY) -> dict[str, str]:
    return {"X-Service-API-Key": key}


def _bearer_headers(user: User, settings: Settings) -> dict[str, str]:
    token = create_access_token(
        subject=str(user.id),
        role=user.role.value,
        secret_key=settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
        expires_minutes=30,
    )
    return {"Authorization": f"Bearer {token}"}


def test_production_refuses_to_start_without_service_api_key(tmp_path: Path) -> None:
    db_file = tmp_path / "prod_check.db"
    prod_settings = Settings(
        app_env="production",
        database_url=f"sqlite:///{db_file.as_posix()}",
        jwt_secret_key="prod-jwt-secret-key-at-least-32-characters-long",
        n8n_service_api_key=None,
    )
    with pytest.raises(RuntimeError, match="N8N_SERVICE_API_KEY"):
        create_app(prod_settings)

    prod_blank_key = Settings(
        app_env="production",
        database_url=f"sqlite:///{db_file.as_posix()}",
        jwt_secret_key="prod-jwt-secret-key-at-least-32-characters-long",
        n8n_service_api_key="   ",
    )
    with pytest.raises(RuntimeError, match="N8N_SERVICE_API_KEY"):
        create_app(prod_blank_key)

    prod_configured = Settings(
        app_env="production",
        database_url=f"sqlite:///{db_file.as_posix()}",
        jwt_secret_key="prod-jwt-secret-key-at-least-32-characters-long",
        n8n_service_api_key=SERVICE_API_KEY,
    )
    app = create_app(prod_configured)
    assert app is not None


def _seed_chatbot_world(db: Session) -> dict[str, object]:
    now = datetime.now(timezone.utc)
    region = Region(name="Pune Chatbot", center_lat=18.5167, center_lng=73.8415, radius_km=20.0)
    owner = User(
        full_name="Owner One",
        email="owner1@chatbot.dev",
        phone="+919822200001",
        password_hash=hash_password("Pass1234!"),
        role=UserRole.OWNER,
        is_verified=True,
    )
    customer_a = User(
        full_name="Aarav Customer",
        email="aarav@chatbot.dev",
        phone="+919822200101",
        password_hash=hash_password("Pass1234!"),
        role=UserRole.CUSTOMER,
        is_verified=True,
    )
    customer_b = User(
        full_name="Priya Customer",
        email="priya@chatbot.dev",
        phone="+919822200102",
        password_hash=hash_password("Pass1234!"),
        role=UserRole.CUSTOMER,
        is_verified=True,
    )
    db.add_all([region, owner, customer_a, customer_b])
    db.flush()

    def create_mess(
        *,
        slug: str,
        name: str,
        locality: str,
        lat: float,
        lng: float,
        dietary: DietaryPreference,
        price: Decimal,
        items: list[tuple[str, str | None, bool]],
        is_open: bool = True,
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
            phone="+919800000099",
            timings="8:00 AM - 10:00 PM",
            closes_at="10:00 PM",
            meal_plan="Daily / Monthly",
            about=f"Home-style food at {name}",
            is_open=is_open,
            is_verified=True,
            verification_status=VerificationStatus.APPROVED,
            qr_token_secret=f"qr-{slug}",
        )
        db.add(mess)
        db.flush()

        thali = Thali(
            mess_id=mess.id,
            name=f"{name} Signature Thali",
            dietary_preference=dietary,
            original_price=price,
            is_available=True,
            is_signature=True,
        )
        db.add(thali)
        db.flush()

        for item_name, qty_spec, available in items:
            mi = MenuItem(
                mess_id=mess.id,
                name=item_name,
                dietary_preference=dietary,
                quantity_note=qty_spec,
                is_available=available,
            )
            db.add(mi)
            db.flush()
            db.add(ThaliItem(thali_id=thali.id, menu_item_id=mi.id, quantity_spec=qty_spec))

        db.add(
            WeeklyMenuEntry(
                mess_id=mess.id,
                thali_id=thali.id,
                day_of_week=now.date().weekday(),
                meal_slot=MealSlotType.LUNCH,
                time_window="12:00 - 3:00 PM",
                dietary_preference=dietary,
                items_summary=[i[0] for i in items if i[2]],
                quantity_note="Unlimited dal & rice",
            )
        )
        return mess, thali

    # Alpha: Original ₹120, flat ₹40 coupon -> Effective ₹80 (cheapest after coupon!)
    # Also has an expired coupon and a high min-order coupon.
    alpha, alpha_thali = create_mess(
        slug="alpha-home-mess",
        name="Alpha Home Mess",
        locality="Deccan",
        lat=18.5170,
        lng=73.8420,
        dietary=DietaryPreference.VEG,
        price=Decimal("120.00"),
        items=[
            ("Chapati", "3 pcs", True),
            ("Dal Tadka", "1 bowl", True),
            ("Jeera Rice", "1 plate", True),
            ("Paneer Sabzi", "1 bowl", True),
            ("Unavailable Sweet", "1 pc", False),
        ],
    )
    alpha_coupon_good = Coupon(
        mess_id=alpha.id,
        code="SAVE40",
        title="Flat ₹40 off",
        discount_type=DiscountType.FLAT,
        discount_value=Decimal("40.00"),
        min_order_value=Decimal("100.00"),
        applicable_categories=["veg"],
        expires_at=now + timedelta(days=5),
        usage_count=0,
        usage_limit=50,
        per_customer_limit=1,
        is_active=True,
    )
    alpha_coupon_expired = Coupon(
        mess_id=alpha.id,
        code="OLD10",
        title="Expired offer",
        discount_type=DiscountType.FLAT,
        discount_value=Decimal("10.00"),
        min_order_value=Decimal("0.00"),
        applicable_categories=[],
        expires_at=now - timedelta(days=1),
        usage_count=0,
        usage_limit=50,
        per_customer_limit=1,
        is_active=True,
    )
    alpha_coupon_min = Coupon(
        mess_id=alpha.id,
        code="BIG200",
        title="Min order ₹200",
        discount_type=DiscountType.FLAT,
        discount_value=Decimal("50.00"),
        min_order_value=Decimal("200.00"),
        applicable_categories=[],
        expires_at=now + timedelta(days=5),
        usage_count=0,
        usage_limit=50,
        per_customer_limit=1,
        is_active=True,
    )
    # Second thali at Alpha (Non-Veg) to verify multi-thali detail view
    alpha_nonveg_thali = Thali(
        mess_id=alpha.id,
        name="Alpha Egg Curry Thali",
        dietary_preference=DietaryPreference.NON_VEG,
        original_price=Decimal("140.00"),
        is_available=True,
        is_signature=False,
    )
    db.add_all([alpha_coupon_good, alpha_coupon_expired, alpha_coupon_min, alpha_nonveg_thali])
    db.flush()
    egg_item = MenuItem(
        mess_id=alpha.id,
        name="Egg Curry",
        dietary_preference=DietaryPreference.NON_VEG,
        quantity_note="2 eggs",
        is_available=True,
    )
    db.add(egg_item)
    db.flush()
    db.add(ThaliItem(thali_id=alpha_nonveg_thali.id, menu_item_id=egg_item.id, quantity_spec="2 eggs"))

    # Beta: Original ₹95, NO coupons -> Effective ₹95 (appears cheaper without coupon, pricier with coupon)
    beta, beta_thali = create_mess(
        slug="beta-jain-kitchen",
        name="Beta Jain Kitchen",
        locality="Kothrud",
        lat=18.5074,
        lng=73.8077,
        dietary=DietaryPreference.JAIN,
        price=Decimal("95.00"),
        items=[
            ("Phulka", "4 pcs", True),
            ("Jain Dal", "1 bowl", True),
        ],
    )

    # Gamma: Closed mess (should be excluded by default open_only=True)
    gamma, _ = create_mess(
        slug="gamma-closed-mess",
        name="Gamma Closed Mess",
        locality="Deccan",
        lat=18.5168,
        lng=73.8416,
        dietary=DietaryPreference.VEG,
        price=Decimal("70.00"),
        items=[("Poha", "1 plate", True)],
        is_open=False,
    )

    db.commit()
    return {
        "owner": owner,
        "customer_a": customer_a,
        "customer_b": customer_b,
        "alpha": alpha,
        "alpha_thali": alpha_thali,
        "alpha_nonveg_thali": alpha_nonveg_thali,
        "alpha_coupon_good": alpha_coupon_good,
        "beta": beta,
        "beta_thali": beta_thali,
        "gamma": gamma,
        "now": now,
    }


def test_tool_endpoints_reject_missing_and_invalid_service_api_key(
    client: TestClient, db_session: Session
) -> None:
    _seed_chatbot_world(db_session)

    # Missing header -> 401
    res_missing = client.get("/api/chatbot/tools/discover")
    assert res_missing.status_code == 401
    assert "detail" in res_missing.json()

    # Invalid header -> 403
    res_bad = client.get("/api/chatbot/tools/discover", headers=_service_headers("wrong-key"))
    assert res_bad.status_code == 403
    assert "detail" in res_bad.json()


def test_tool_endpoints_fail_closed_when_service_key_unset_in_dev(tmp_path: Path) -> None:
    db_file = tmp_path / "unset_key.db"
    settings = Settings(
        app_env="test",
        database_url=f"sqlite:///{db_file.as_posix()}",
        jwt_secret_key="test-jwt-secret-key-at-least-32-characters-long",
        n8n_service_api_key=None,
    )
    app = create_app(settings)
    app.state.skip_init_db = True
    with TestClient(app) as unconfigured_client:
        res = unconfigured_client.get(
            "/api/chatbot/tools/discover",
            headers=_service_headers("anything"),
        )
        assert res.status_code == 503
        assert "detail" in res.json()


def test_discover_tool_ranks_by_coupon_adjusted_effective_price_and_filters(
    client: TestClient, db_session: Session
) -> None:
    _seed_chatbot_world(db_session)

    res = client.get(
        "/api/chatbot/tools/discover",
        params={"locality": "Deccan", "radius_km": 10, "sort_by": "lowest_final_price"},
        headers=_service_headers(),
    )
    assert res.status_code == 200
    body = res.json()
    messes = body["messes"]
    assert body["count"] == 2
    # Closed mess (gamma, ₹70) is excluded by default (open_only=true).
    # Alpha (₹120 - ₹40 = ₹80) beats Beta (₹95).
    assert [m["slug"] for m in messes] == ["alpha-home-mess", "beta-jain-kitchen"]

    alpha = messes[0]
    assert alpha["original_price"] == 120.0
    assert alpha["effective_price"] == 80.0
    assert alpha["discount_amount"] == 40.0
    assert alpha["applied_coupon"]["code"] == "SAVE40"
    rejected_codes = {r["code"]: r["reason"] for r in alpha["rejected_coupons"]}
    assert rejected_codes["OLD10"] == "Expired"
    assert rejected_codes["BIG200"] == "Min order ₹200"
    assert alpha["verified_item_count"] == 4  # Unavailable Sweet excluded
    assert alpha["is_open"] is True
    assert alpha["dietary"] == "veg"
    assert isinstance(alpha["distance_km"], float)

    # Filtering by max_price=85 against Effective Price returns Alpha (even though Original Price is ₹120)
    res_budget = client.get(
        "/api/chatbot/tools/discover",
        params={"locality": "Deccan", "max_price": 85},
        headers=_service_headers(),
    )
    assert res_budget.status_code == 200
    assert [m["slug"] for m in res_budget.json()["messes"]] == ["alpha-home-mess"]

    # Dietary filter
    res_jain = client.get(
        "/api/chatbot/tools/discover",
        params={"locality": "Deccan", "dietary": "jain"},
        headers=_service_headers(),
    )
    assert res_jain.status_code == 200
    assert [m["slug"] for m in res_jain.json()["messes"]] == ["beta-jain-kitchen"]

    # min_items filter
    res_items = client.get(
        "/api/chatbot/tools/discover",
        params={"locality": "Deccan", "min_items": 4},
        headers=_service_headers(),
    )
    assert res_items.status_code == 200
    assert [m["slug"] for m in res_items.json()["messes"]] == ["alpha-home-mess"]

    # Including closed messes explicitly returns gamma too
    res_with_closed = client.get(
        "/api/chatbot/tools/discover",
        params={"locality": "Deccan", "open_only": "false", "sort_by": "lowest_final_price"},
        headers=_service_headers(),
    )
    assert res_with_closed.status_code == 200
    assert [m["slug"] for m in res_with_closed.json()["messes"]] == [
        "gamma-closed-mess",
        "alpha-home-mess",
        "beta-jain-kitchen",
    ]

    # Empty result handling
    res_empty = client.get(
        "/api/chatbot/tools/discover",
        params={"locality": "Deccan", "max_price": 10},
        headers=_service_headers(),
    )
    assert res_empty.status_code == 200
    assert res_empty.json()["count"] == 0
    assert res_empty.json()["messes"] == []


def test_mess_detail_tool_returns_weekly_menu_thalis_and_coupon_breakdown(
    client: TestClient, db_session: Session, test_settings: Settings
) -> None:
    world = _seed_chatbot_world(db_session)
    alpha: Mess = world["alpha"]  # type: ignore[assignment]
    customer_a: User = world["customer_a"]  # type: ignore[assignment]
    customer_b: User = world["customer_b"]  # type: ignore[assignment]
    coupon_good: Coupon = world["alpha_coupon_good"]  # type: ignore[assignment]

    # Record a redemption for customer_a only
    db_session.add(
        CouponRedemption(
            coupon_id=coupon_good.id,
            user_id=customer_a.id,
            discount_amount=Decimal("40.00"),
        )
    )
    db_session.commit()

    # Anonymous service call sees SAVE40 applied on the Veg thali and rejected on the Non-Veg thali
    res = client.get(
        f"/api/chatbot/tools/messes/{alpha.slug}",
        headers=_service_headers(),
    )
    assert res.status_code == 200
    detail = res.json()
    assert detail["slug"] == "alpha-home-mess"
    assert detail["original_price"] == 120.0
    assert detail["effective_price"] == 80.0
    assert detail["applied_coupon"]["code"] == "SAVE40"
    rejected_map = {r["code"]: r["reason"] for r in detail["rejected_coupons"]}
    assert rejected_map == {"OLD10": "Expired", "BIG200": "Min order ₹200"}
    assert detail["verified_item_count"] == 4
    assert len(detail["weekly_menu"]) == 1
    assert detail["weekly_menu"][0]["lunch"]["items"] == [
        "Chapati",
        "Dal Tadka",
        "Jeera Rice",
        "Paneer Sabzi",
    ]
    assert len(detail["thalis"]) == 2
    by_name = {t["name"]: t for t in detail["thalis"]}
    nonveg = by_name["Alpha Egg Curry Thali"]
    assert nonveg["dietary"] == "non-veg"
    assert nonveg["effective_price"] == 140.0
    assert nonveg["applied_coupon"] is None
    assert nonveg["items"] == [{"name": "Egg Curry", "quantity_spec": "2 eggs", "dietary": "non-veg"}]
    nonveg_rejected = {r["code"]: r["reason"] for r in nonveg["rejected_coupons"]}
    assert nonveg_rejected["SAVE40"] == "Only for veg"

    # Verified customer_a has already exhausted SAVE40 -> per-customer limit reached
    headers_a = {**_service_headers(), **_bearer_headers(customer_a, test_settings)}
    res_a = client.get(f"/api/chatbot/tools/messes/{alpha.id}", headers=headers_a)
    assert res_a.status_code == 200
    detail_a = res_a.json()
    assert detail_a["applied_coupon"] is None
    assert detail_a["effective_price"] == 120.0
    assert {r["code"]: r["reason"] for r in detail_a["rejected_coupons"]}["SAVE40"] == (
        "Per-customer limit reached"
    )

    # Mismatched customer_id query param is rejected
    res_mismatch = client.get(
        f"/api/chatbot/tools/messes/{alpha.slug}",
        params={"customer_id": customer_b.id},
        headers=headers_a,
    )
    assert res_mismatch.status_code == 403

    # Unknown mess -> 404
    res_404 = client.get("/api/chatbot/tools/messes/does-not-exist", headers=_service_headers())
    assert res_404.status_code == 404


def test_customer_activity_tool_enforces_auth_and_cross_customer_isolation(
    client: TestClient, db_session: Session, test_settings: Settings
) -> None:
    world = _seed_chatbot_world(db_session)
    owner: User = world["owner"]  # type: ignore[assignment]
    customer_a: User = world["customer_a"]  # type: ignore[assignment]
    customer_b: User = world["customer_b"]  # type: ignore[assignment]
    alpha: Mess = world["alpha"]  # type: ignore[assignment]
    alpha_thali: Thali = world["alpha_thali"]  # type: ignore[assignment]
    beta: Mess = world["beta"]  # type: ignore[assignment]
    beta_thali: Thali = world["beta_thali"]  # type: ignore[assignment]
    coupon_good: Coupon = world["alpha_coupon_good"]  # type: ignore[assignment]
    now: datetime = world["now"]  # type: ignore[assignment]

    # Customer A records: 1 active order, 1 past order, 1 subscription, 1 verified visit, 1 complaint
    active_order_a = Order(
        customer_id=customer_a.id,
        mess_id=alpha.id,
        thali_id=alpha_thali.id,
        coupon_id=coupon_good.id,
        original_price=Decimal("120.00"),
        discount_amount=Decimal("40.00"),
        fee_amount=Decimal("0.00"),
        final_price=Decimal("80.00"),
        status=OrderStatus.CONFIRMED,
        payment_status=PaymentStatus.PENDING,
    )
    past_order_a = Order(
        customer_id=customer_a.id,
        mess_id=alpha.id,
        thali_id=alpha_thali.id,
        original_price=Decimal("120.00"),
        discount_amount=Decimal("0.00"),
        fee_amount=Decimal("0.00"),
        final_price=Decimal("120.00"),
        status=OrderStatus.COMPLETED,
        payment_status=PaymentStatus.PAID,
    )
    sub_a = Subscription(
        customer_id=customer_a.id,
        mess_id=alpha.id,
        thali_id=alpha_thali.id,
        plan_type=SubscriptionPlan.WEEKLY,
        status=SubscriptionStatus.ACTIVE,
        start_date=now.date(),
        end_date=now.date() + timedelta(days=6),
        price_per_cycle=Decimal("840.00"),
    )
    visit_a = VerifiedVisit(
        customer_id=customer_a.id,
        mess_id=alpha.id,
        qr_token_hash="hash-a",
        verified_at=now,
    )
    complaint_a = Complaint(
        customer_id=customer_a.id,
        mess_id=alpha.id,
        category="hygiene",
        description="Tables could be cleaner during peak lunch hour.",
        status=ComplaintStatus.OPEN,
    )

    # Customer B records (must NEVER appear in Customer A's response)
    order_b = Order(
        customer_id=customer_b.id,
        mess_id=beta.id,
        thali_id=beta_thali.id,
        original_price=Decimal("95.00"),
        discount_amount=Decimal("0.00"),
        fee_amount=Decimal("0.00"),
        final_price=Decimal("95.00"),
        status=OrderStatus.PREPARING,
        payment_status=PaymentStatus.PAID,
    )
    sub_b = Subscription(
        customer_id=customer_b.id,
        mess_id=beta.id,
        thali_id=beta_thali.id,
        plan_type=SubscriptionPlan.MONTHLY,
        status=SubscriptionStatus.ACTIVE,
        start_date=now.date(),
        end_date=now.date() + timedelta(days=29),
        price_per_cycle=Decimal("2850.00"),
    )
    visit_b = VerifiedVisit(
        customer_id=customer_b.id,
        mess_id=beta.id,
        qr_token_hash="hash-b",
        verified_at=now,
    )
    complaint_b = Complaint(
        customer_id=customer_b.id,
        mess_id=beta.id,
        category="quantity",
        description="Rice portion was smaller than listed on the menu.",
        status=ComplaintStatus.INVESTIGATING,
    )
    db_session.add_all(
        [active_order_a, past_order_a, sub_a, visit_a, complaint_a, order_b, sub_b, visit_b, complaint_b]
    )
    db_session.commit()

    # Missing customer JWT -> 401
    res_no_jwt = client.get("/api/chatbot/tools/customer/activity", headers=_service_headers())
    assert res_no_jwt.status_code == 401

    # Missing service key even with valid customer JWT -> 401
    res_no_key = client.get(
        "/api/chatbot/tools/customer/activity",
        headers=_bearer_headers(customer_a, test_settings),
    )
    assert res_no_key.status_code == 401

    # Owner JWT -> 403
    res_owner = client.get(
        "/api/chatbot/tools/customer/activity",
        headers={**_service_headers(), **_bearer_headers(owner, test_settings)},
    )
    assert res_owner.status_code == 403

    # Customer A requesting Customer B's customer_id -> 403
    headers_a = {**_service_headers(), **_bearer_headers(customer_a, test_settings)}
    res_cross = client.get(
        "/api/chatbot/tools/customer/activity",
        params={"customer_id": customer_b.id},
        headers=headers_a,
    )
    assert res_cross.status_code == 403

    # Customer A gets strictly their own activity
    res_a = client.get(
        "/api/chatbot/tools/customer/activity",
        params={"customer_id": customer_a.id},
        headers=headers_a,
    )
    assert res_a.status_code == 200
    data = res_a.json()
    assert data["customer_id"] == customer_a.id

    assert [o["id"] for o in data["active_orders"]] == [active_order_a.id]
    assert data["active_orders"][0]["original_price"] == 120.0
    assert data["active_orders"][0]["effective_price"] == 80.0
    assert data["active_orders"][0]["applied_coupon"] == "SAVE40"

    assert [o["id"] for o in data["past_orders"]] == [past_order_a.id]
    assert data["past_orders"][0]["status"] == "completed"

    assert [s["id"] for s in data["subscriptions"]] == [sub_a.id]
    assert data["subscriptions"][0]["plan_type"] == "weekly"

    assert [v["id"] for v in data["verified_visits"]] == [visit_a.id]
    assert [c["id"] for c in data["complaints"]] == [complaint_a.id]
    assert data["complaints"][0]["category"] == "hygiene"


def test_chatbot_tool_routes_are_strictly_read_only(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()
    tool_paths = {
        path: list(methods.keys())
        for path, methods in schema["paths"].items()
        if path.startswith("/api/chatbot/tools")
    }
    assert tool_paths, "Expected /api/chatbot/tools/* routes in OpenAPI schema"
    for path, methods in tool_paths.items():
        assert set(methods) == {"get"}, f"Non-GET method exposed on {path}: {methods}"
