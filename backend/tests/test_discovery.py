from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, hash_secret_value
from app.db.models import (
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
    Thali,
    ThaliItem,
    User,
    UserRole,
    VerificationStatus,
    VerifiedReview,
    VerifiedVisit,
    WeeklyMenuEntry,
)
from app.domain.adapters import InMemoryCacheAdapter
from app.domain.discovery import DiscoveryEngine, DiscoveryFilters, SortOption


def _seed_discovery_world(db: Session) -> dict[str, object]:
    now = datetime.now(timezone.utc)
    region = Region(name="Pune Discovery", center_lat=18.5167, center_lng=73.8415, radius_km=20.0)
    owner = User(
        full_name="Owner One",
        email="owner1@disc.dev",
        phone="+919811100001",
        password_hash=hash_password("Pass1234!"),
        role=UserRole.OWNER,
        is_verified=True,
    )
    customers = [
        User(
            full_name=f"Customer {i}",
            email=f"cust{i}@disc.dev",
            phone=f"+91981110010{i}",
            password_hash=hash_password("Pass1234!"),
            role=UserRole.CUSTOMER,
            is_verified=True,
        )
        for i in range(1, 5)
    ]
    db.add_all([region, owner, *customers])
    db.flush()

    def create_mess(
        *,
        slug: str,
        name: str,
        lat: float,
        lng: float,
        dietary: DietaryPreference,
        price: Decimal,
        items: list[tuple[str, bool]],
        is_open: bool = True,
        meal_plan: str = "Daily / Monthly",
        locality: str = "Deccan",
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
            phone="+919800000001",
            timings="8:00 AM - 10:00 PM",
            closes_at="10:00 PM",
            meal_plan=meal_plan,
            about=f"About {name}",
            is_open=is_open,
            is_verified=True,
            verification_status=VerificationStatus.APPROVED,
            qr_token_secret=f"qr-{slug}",
        )
        db.add(mess)
        db.flush()

        thali = Thali(
            mess_id=mess.id,
            name=f"{name} Thali",
            dietary_preference=dietary,
            original_price=price,
            is_available=True,
            is_signature=True,
        )
        db.add(thali)
        db.flush()

        for item_name, available in items:
            mi = MenuItem(
                mess_id=mess.id,
                name=item_name,
                dietary_preference=dietary,
                is_available=available,
            )
            db.add(mi)
            db.flush()
            db.add(ThaliItem(thali_id=thali.id, menu_item_id=mi.id))

        for day_idx in range(7):
            db.add(
                WeeklyMenuEntry(
                    mess_id=mess.id,
                    thali_id=thali.id,
                    day_of_week=day_idx,
                    meal_slot=MealSlotType.LUNCH,
                    time_window="12:00 - 3:00 PM",
                    dietary_preference=dietary,
                    items_summary=[name for name, avail in items if avail],
                    quantity_note="Standard",
                )
            )
        return mess, thali

    # Mess A: Rs 85 Veg, 5 verified items, closest (0.1 km)
    mess_a, thali_a = create_mess(
        slug="mess-a",
        name="Mess A Kitchen",
        lat=18.5174,
        lng=73.8408,
        dietary=DietaryPreference.VEG,
        price=Decimal("85.00"),
        items=[("Chapati", True), ("Rice", True), ("Dal", True), ("Sabzi", True), ("Salad", True)],
    )
    # Mess B: Rs 100 Veg with NEAR20 (Rs 20 off -> Effective Price Rs 80), 6 verified items, ~0.4 km
    mess_b, thali_b = create_mess(
        slug="mess-b",
        name="Mess B Home",
        lat=18.5142,
        lng=73.8439,
        dietary=DietaryPreference.VEG,
        price=Decimal("100.00"),
        items=[
            ("Chapati", True),
            ("Rice", True),
            ("Dal Fry", True),
            ("Paneer", True),
            ("Salad", True),
            ("Curd", True),
        ],
    )
    near20 = Coupon(
        mess_id=mess_b.id,
        code="NEAR20",
        title="Rs 20 off daily thali",
        discount_type=DiscountType.FLAT,
        discount_value=Decimal("20.00"),
        min_order_value=Decimal("80.00"),
        applicable_categories=["veg"],
        expires_at=now + timedelta(days=30),
        usage_count=5,
        usage_limit=100,
        per_customer_limit=1,
        is_active=True,
    )
    expired_offer = Coupon(
        mess_id=mess_b.id,
        code="OLDEXP",
        title="Expired offer",
        discount_type=DiscountType.FLAT,
        discount_value=Decimal("40.00"),
        min_order_value=Decimal("50.00"),
        applicable_categories=["veg"],
        expires_at=now - timedelta(days=2),
        usage_count=0,
        usage_limit=50,
        per_customer_limit=1,
        is_active=True,
    )
    # Mess C: Rs 95 Jain, 4 available + 1 unavailable (total available = 4, should fail min_items=5)
    mess_c, thali_c = create_mess(
        slug="mess-c-jain",
        name="Satvik Jain Mess",
        lat=18.5266,
        lng=73.8476,  # ~1.3 km from Deccan
        dietary=DietaryPreference.JAIN,
        price=Decimal("95.00"),
        items=[
            ("Chapati", True),
            ("Rice", True),
            ("Yellow Dal", True),
            ("Dudhi", True),
            ("Sweet", False),
        ],
        locality="Shivajinagar",
    )
    # Mess D: Closed non-veg mess 6 km away (inside 10km, outside 5km)
    mess_d, thali_d = create_mess(
        slug="mess-d-far",
        name="Far Student Mess",
        lat=18.5679,
        lng=73.9143,  # Viman Nagar ~9.6 km
        dietary=DietaryPreference.NON_VEG,
        price=Decimal("110.00"),
        items=[("Chapati", True), ("Rice", True), ("Chicken Curry", True)],
        is_open=False,
        locality="Viman Nagar",
    )
    db.add_all([near20, expired_offer])
    db.flush()

    # Orders: Mess C has 3, Mess A has 2, Mess B has 1
    for i in range(3):
        db.add(
            Order(
                customer_id=customers[i].id,
                mess_id=mess_c.id,
                thali_id=thali_c.id,
                original_price=Decimal("95.00"),
                final_price=Decimal("95.00"),
                status=OrderStatus.COMPLETED,
                payment_status=PaymentStatus.PAID,
            )
        )
    for i in range(2):
        db.add(
            Order(
                customer_id=customers[i].id,
                mess_id=mess_a.id,
                thali_id=thali_a.id,
                original_price=Decimal("85.00"),
                final_price=Decimal("85.00"),
                status=OrderStatus.COMPLETED,
                payment_status=PaymentStatus.PAID,
            )
        )
    order_b = Order(
        customer_id=customers[0].id,
        mess_id=mess_b.id,
        thali_id=thali_b.id,
        coupon_id=near20.id,
        original_price=Decimal("100.00"),
        discount_amount=Decimal("20.00"),
        final_price=Decimal("80.00"),
        status=OrderStatus.COMPLETED,
        payment_status=PaymentStatus.PAID,
    )
    # Cancelled order shouldn't inflate order count
    db.add(
        Order(
            customer_id=customers[3].id,
            mess_id=mess_b.id,
            thali_id=thali_b.id,
            original_price=Decimal("100.00"),
            final_price=Decimal("100.00"),
            status=OrderStatus.CANCELLED,
            payment_status=PaymentStatus.REFUNDED,
        )
    )
    db.add(order_b)
    db.flush()

    # Customer 0 already redeemed NEAR20 once (hits per_customer_limit=1)
    db.add(
        CouponRedemption(
            coupon_id=near20.id,
            user_id=customers[0].id,
            order_id=order_b.id,
            discount_amount=Decimal("20.00"),
        )
    )

    # Verified visits: Mess A has 3, Mess B has 1
    for i in range(3):
        db.add(
            VerifiedVisit(
                customer_id=customers[i].id,
                mess_id=mess_a.id,
                qr_token_hash=hash_secret_value(f"tok-a-{i}", mess_a.qr_token_secret),
            )
        )
    db.add(
        VerifiedVisit(
            customer_id=customers[0].id,
            mess_id=mess_b.id,
            qr_token_hash=hash_secret_value("tok-b-0", mess_b.qr_token_secret),
        )
    )

    # Verified reviews: Mess C=5.0, Mess B=4.5, Mess A=3.5
    db.add_all(
        [
            VerifiedReview(
                customer_id=customers[0].id,
                mess_id=mess_c.id,
                taste=5,
                hygiene=5,
                quantity=5,
                affordability=5,
                overall=5.0,
                comment="Spotless Jain kitchen",
            ),
            VerifiedReview(
                customer_id=customers[0].id,
                mess_id=mess_b.id,
                taste=5,
                hygiene=4,
                quantity=5,
                affordability=4,
                overall=4.5,
                comment="Great value with NEAR20",
            ),
            VerifiedReview(
                customer_id=customers[0].id,
                mess_id=mess_a.id,
                taste=4,
                hygiene=3,
                quantity=3,
                affordability=4,
                overall=3.5,
                comment="Decent everyday food",
            ),
        ]
    )
    db.commit()

    return {
        "customer_used_coupon": customers[0],
        "customer_fresh": customers[1],
        "mess_a": mess_a,
        "mess_b": mess_b,
        "mess_c": mess_c,
        "mess_d": mess_d,
    }


def test_discovery_smart_thali_filters_on_effective_price_and_verified_items(
    client: TestClient, db_session: Session
) -> None:
    _seed_discovery_world(db_session)

    # Veg, max_price=90 (on Effective Price!), min_items=5, sorted by lowest_final_price
    resp = client.get(
        "/api/discovery",
        params={
            "dietary": "veg",
            "max_price": "90",
            "min_items": "5",
            "sort_by": "lowest_final_price",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert [m["slug"] for m in data] == ["mess-b", "mess-a"]

    mess_b = data[0]
    assert mess_b["original_price"] == 100.0
    assert mess_b["effective_price"] == 80.0
    assert mess_b["pricing"]["applied_coupon"]["code"] == "NEAR20"
    assert mess_b["verified_item_count"] == 6

    # Expired coupon OLDEXP must NEVER appear in available coupons, only rejected reasons
    assert [c["code"] for c in mess_b["coupons"]] == ["NEAR20"]
    assert {r["code"]: r["reason"] for r in mess_b["pricing"]["rejected_coupons"]} == {
        "OLDEXP": "Expired"
    }

    # min_items=5 must exclude Mess C (only 4 available items; 1 is unavailable)
    jain_resp = client.get("/api/discovery", params={"dietary": "jain", "min_items": "5"})
    assert jain_resp.status_code == 200
    assert jain_resp.json() == []

    jain_4 = client.get("/api/discovery", params={"dietary": "jain", "min_items": "4"})
    assert [m["slug"] for m in jain_4.json()] == ["mess-c-jain"]


def test_discovery_supports_radius_open_only_and_all_seven_sorts(
    client: TestClient, db_session: Session
) -> None:
    _seed_discovery_world(db_session)

    # Radius filtering from Deccan (18.5167, 73.8415)
    within_1km = client.get(
        "/api/discovery",
        params={"lat": 18.5167, "lng": 73.8415, "radius_km": 1},
    ).json()
    assert [m["slug"] for m in within_1km] == ["mess-a", "mess-b"]

    within_3km = client.get(
        "/api/discovery",
        params={"lat": 18.5167, "lng": 73.8415, "radius_km": 3},
    ).json()
    assert [m["slug"] for m in within_3km] == ["mess-a", "mess-b", "mess-c-jain"]

    open_only = client.get("/api/discovery", params={"open_only": "true"}).json()
    assert "mess-d-far" not in [m["slug"] for m in open_only]

    # All 7 sorts
    by_nearest = [m["slug"] for m in client.get("/api/discovery", params={"sort_by": "nearest"}).json()]
    assert by_nearest == ["mess-a", "mess-b", "mess-c-jain", "mess-d-far"]

    by_price = [
        m["slug"]
        for m in client.get("/api/discovery", params={"sort_by": "lowest_final_price"}).json()
    ]
    assert by_price == ["mess-b", "mess-a", "mess-c-jain", "mess-d-far"]

    by_rating = [
        m["slug"]
        for m in client.get("/api/discovery", params={"sort_by": "highest_rated"}).json()
    ]
    assert by_rating[:3] == ["mess-c-jain", "mess-b", "mess-a"]

    by_orders = [
        m["slug"]
        for m in client.get("/api/discovery", params={"sort_by": "most_ordered"}).json()
    ]
    assert by_orders[:3] == ["mess-c-jain", "mess-a", "mess-b"]

    by_visits = [
        m["slug"]
        for m in client.get("/api/discovery", params={"sort_by": "most_visited"}).json()
    ]
    assert by_visits[:2] == ["mess-a", "mess-b"]

    by_avail = [
        m["slug"]
        for m in client.get("/api/discovery", params={"sort_by": "currently_available"}).json()
    ]
    assert by_avail[-1] == "mess-d-far"

    by_value = client.get("/api/discovery", params={"sort_by": "best_value"}).json()
    assert len(by_value) == 4
    assert by_value[0]["slug"] == "mess-b"
    assert by_value[0]["best_value_score"] >= by_value[1]["best_value_score"]


def test_discovery_enforces_per_customer_coupon_limit_for_authenticated_user(
    client: TestClient, db_session: Session
) -> None:
    world = _seed_discovery_world(db_session)
    used_user: User = world["customer_used_coupon"]  # type: ignore[assignment]
    fresh_user: User = world["customer_fresh"]  # type: ignore[assignment]
    settings = client.app.state.settings

    used_token = create_access_token(
        subject=str(used_user.id),
        role=used_user.role.value,
        secret_key=settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
        expires_minutes=30,
    )
    fresh_token = create_access_token(
        subject=str(fresh_user.id),
        role=fresh_user.role.value,
        secret_key=settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
        expires_minutes=30,
    )

    # Returning customer already hit per_customer_limit=1 on NEAR20 -> pays Rs 100
    # AND NEAR20 must NOT appear in available coupons[]
    used_detail = client.get(
        "/api/messes/mess-b",
        headers={"Authorization": f"Bearer {used_token}"},
    ).json()
    assert used_detail["effective_price"] == 100.0
    assert used_detail["pricing"]["applied_coupon"] is None
    assert used_detail["coupons"] == []
    assert {r["code"]: r["reason"] for r in used_detail["pricing"]["rejected_coupons"]} == {
        "NEAR20": "Per-customer limit reached",
        "OLDEXP": "Expired",
    }

    # Invalid bearer token must return 401 instead of silently downgrading to anonymous
    bad_auth = client.get(
        "/api/messes/mess-b",
        headers={"Authorization": "Bearer not-a-valid-jwt"},
    )
    assert bad_auth.status_code == 401

    # Fresh customer still gets NEAR20 -> pays Rs 80
    fresh_detail = client.get(
        "/api/messes/mess-b",
        headers={"Authorization": f"Bearer {fresh_token}"},
    ).json()
    assert fresh_detail["effective_price"] == 80.0
    assert fresh_detail["pricing"]["applied_coupon"]["code"] == "NEAR20"
    assert [c["code"] for c in fresh_detail["coupons"]] == ["NEAR20"]


def test_mess_detail_compare_localities_and_cache_seam(
    client: TestClient, db_session: Session
) -> None:
    world = _seed_discovery_world(db_session)
    mess_b: Mess = world["mess_b"]  # type: ignore[assignment]

    # Lookup by slug and numeric ID
    by_slug = client.get("/api/messes/mess-b")
    by_id = client.get(f"/api/messes/{mess_b.id}")
    assert by_slug.status_code == 200
    assert by_id.status_code == 200
    assert by_slug.json()["slug"] == by_id.json()["slug"] == "mess-b"
    assert len(by_slug.json()["weekly_menu"]) == 7
    assert client.get("/api/messes/does-not-exist").status_code == 404

    # Side-by-side comparison endpoint ranks Mess B (80) ahead of Mess A (85)
    compare = client.get("/api/discovery/compare", params={"ids": "mess-a,mess-b"})
    assert compare.status_code == 200
    assert [m["slug"] for m in compare.json()] == ["mess-b", "mess-a"]
    assert client.get("/api/discovery/compare", params={"ids": " , "}).status_code == 400
    assert (
        client.get("/api/discovery/compare", params={"ids": "a,b,c,d,e"}).status_code == 400
    )

    # Localities endpoint
    locs = client.get("/api/discovery/localities")
    assert locs.status_code == 200
    assert "Deccan" in [l["name"] for l in locs.json()]

    # CachePort seam stores on miss and returns cached result on hit (observable calls)
    class RecordingCache:
        def __init__(self) -> None:
            self.inner = InMemoryCacheAdapter()
            self.get_hits = 0
            self.set_calls = 0

        def get(self, key: str) -> str | None:
            val = self.inner.get(key)
            if val is not None:
                self.get_hits += 1
            return val

        def set(self, key: str, value: str, ttl_seconds: int = 60) -> None:
            self.set_calls += 1
            self.inner.set(key, value, ttl_seconds)

        def delete(self, key: str) -> None:
            self.inner.delete(key)

    cache = RecordingCache()
    engine = DiscoveryEngine(db_session, cache=cache)
    first = engine.search(DiscoveryFilters(dietary=DietaryPreference.VEG, sort_by=SortOption.LOWEST_FINAL_PRICE))
    second = engine.search(DiscoveryFilters(dietary=DietaryPreference.VEG, sort_by=SortOption.LOWEST_FINAL_PRICE))
    assert cache.set_calls == 1
    assert cache.get_hits == 1
    assert first == second


def test_discovery_integration_covers_all_coupon_rules_and_tiffin_category(
    client: TestClient, db_session: Session
) -> None:
    world = _seed_discovery_world(db_session)
    mess_a: Mess = world["mess_a"]  # type: ignore[assignment]
    mess_a.meal_plan = "Tiffin / Monthly"
    now = datetime.now(timezone.utc)

    db_session.add_all(
        [
            Coupon(
                mess_id=mess_a.id,
                code="PAUSED10",
                title="Paused",
                discount_type=DiscountType.FLAT,
                discount_value=Decimal("10.00"),
                min_order_value=Decimal("50.00"),
                applicable_categories=["veg"],
                expires_at=now + timedelta(days=10),
                usage_count=0,
                usage_limit=20,
                per_customer_limit=1,
                is_active=False,
            ),
            Coupon(
                mess_id=mess_a.id,
                code="LIMITFULL",
                title="Exhausted",
                discount_type=DiscountType.FLAT,
                discount_value=Decimal("15.00"),
                min_order_value=Decimal("50.00"),
                applicable_categories=["veg"],
                expires_at=now + timedelta(days=10),
                usage_count=10,
                usage_limit=10,
                per_customer_limit=1,
                is_active=True,
            ),
            Coupon(
                mess_id=mess_a.id,
                code="MIN120",
                title="High min order",
                discount_type=DiscountType.FLAT,
                discount_value=Decimal("25.00"),
                min_order_value=Decimal("120.00"),
                applicable_categories=["veg"],
                expires_at=now + timedelta(days=10),
                usage_count=0,
                usage_limit=20,
                per_customer_limit=1,
                is_active=True,
            ),
            Coupon(
                mess_id=mess_a.id,
                code="JAINONLY",
                title="Jain only",
                discount_type=DiscountType.FLAT,
                discount_value=Decimal("20.00"),
                min_order_value=Decimal("50.00"),
                applicable_categories=["jain"],
                expires_at=now + timedelta(days=10),
                usage_count=0,
                usage_limit=20,
                per_customer_limit=1,
                is_active=True,
            ),
            Coupon(
                mess_id=mess_a.id,
                code="TIFFINPCT",
                title="20% off tiffin (cap Rs 12)",
                discount_type=DiscountType.PERCENT,
                discount_value=Decimal("20.00"),
                max_discount_cap=Decimal("12.00"),
                min_order_value=Decimal("60.00"),
                applicable_categories=["tiffin"],
                expires_at=now + timedelta(days=10),
                usage_count=0,
                usage_limit=20,
                per_customer_limit=2,
                is_active=True,
            ),
        ]
    )
    db_session.commit()

    detail = client.get("/api/messes/mess-a").json()
    assert detail["pricing"]["applied_coupon"]["code"] == "TIFFINPCT"
    assert detail["pricing"]["discount_amount"] == 12.0
    assert detail["effective_price"] == 73.0
    assert [c["code"] for c in detail["coupons"]] == ["MIN120", "JAINONLY", "TIFFINPCT"]
    reasons = {r["code"]: r["reason"] for r in detail["pricing"]["rejected_coupons"]}
    assert reasons == {
        "PAUSED10": "Offer paused",
        "LIMITFULL": "Usage limit reached",
        "MIN120": "Min order ₹120",
        "JAINONLY": "Only for jain",
    }
