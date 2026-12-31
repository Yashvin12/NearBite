"""Idempotent development seed script for NearBite (ADR-0005).

Populates realistic Pune/Deccan relational rows so discovery pricing, ratings,
owner analytics, and regional admin KPIs derive solely from real database tables.
Usage:
    cd backend
    python -m scripts.seed_dev
"""

import os
import secrets
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password, hash_secret_value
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
    InventoryItem,
    MealSlotType,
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
    WeeklyMenuEntry,
)
from app.db.session import SessionLocal, init_db

DEFAULT_DEV_PASSWORD = os.getenv("NEARBITE_SEED_PASSWORD", "NearBiteDev#2026")


def _get_or_create_region(db: Session) -> Region:
    region = db.scalar(select(Region).where(Region.name == "Pune Central"))
    if region is not None:
        return region
    region = Region(
        name="Pune Central",
        center_lat=18.5167,
        center_lng=73.8415,
        radius_km=20.0,
        is_active=True,
    )
    db.add(region)
    db.flush()
    return region


def _get_or_create_user(
    db: Session,
    *,
    full_name: str,
    email: str,
    phone: str,
    role: UserRole,
    dietary: DietaryPreference = DietaryPreference.VEG,
    region_id: int | None = None,
) -> User:
    user = db.scalar(select(User).where(User.email == email))
    if user is not None:
        return user
    user = User(
        full_name=full_name,
        email=email,
        phone=phone,
        password_hash=hash_password(DEFAULT_DEV_PASSWORD),
        role=role,
        dietary_preference=dietary,
        region_id=region_id,
        is_verified=True,
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user


def _seed_mess_catalog(
    db: Session,
    *,
    owner: User,
    region: Region,
    now: datetime,
) -> dict[str, tuple[Mess, Thali]]:
    specs = [
        {
            "slug": "shivneri-mess",
            "name": "Shivneri Mess",
            "locality": "Deccan",
            "address": "Lane 4, Bhandarkar Road, Deccan Gymkhana, Pune",
            "lat": 18.5174,
            "lng": 73.8404,
            "phone": "+91 98230 11220",
            "timings": "7:00 AM - 9:30 PM",
            "closes_at": "9:30 PM",
            "meal_plan": "Daily / Monthly",
            "about": "Home-style, hygienic Maharashtrian meals near Deccan.",
            "is_open": True,
            "is_verified": True,
            "status": VerificationStatus.APPROVED,
            "dietary": DietaryPreference.VEG,
            "thali_name": "Daily Veg Thali",
            "original_price": Decimal("70.00"),
            "items": ["Rice", "Dal", "Aloo Sabji", "Chapati", "Salad", "Buttermilk"],
            "coupons": [
                {
                    "code": "OLDMAY10",
                    "title": "Expired seasonal offer",
                    "type": DiscountType.FLAT,
                    "value": Decimal("10.00"),
                    "cap": None,
                    "min_order": Decimal("60.00"),
                    "categories": ["veg"],
                    "expires_at": datetime(2025, 5, 31, 18, 29, tzinfo=timezone.utc),
                    "usage_count": 20,
                    "usage_limit": 100,
                }
            ],
        },
        {
            "slug": "aai-mess",
            "name": "Aai Mess",
            "locality": "Deccan",
            "address": "Near Garware Bridge, Karve Road, Deccan, Pune",
            "lat": 18.5142,
            "lng": 73.8439,
            "phone": "+91 98231 44510",
            "timings": "8:00 AM - 10:00 PM",
            "closes_at": "10:00 PM",
            "meal_plan": "Daily / Weekly / Monthly",
            "about": "Fresh home-cooked meals prepared by a family kitchen.",
            "is_open": True,
            "is_verified": True,
            "status": VerificationStatus.APPROVED,
            "dietary": DietaryPreference.VEG,
            "thali_name": "Special Home Thali",
            "original_price": Decimal("100.00"),
            "items": ["Chapati", "Steamed Rice", "Dal Fry", "Paneer Matar", "Salad", "Curd"],
            "coupons": [
                {
                    "code": "NEAR20",
                    "title": "Rs 20 off on Daily Thali",
                    "type": DiscountType.FLAT,
                    "value": Decimal("20.00"),
                    "cap": None,
                    "min_order": Decimal("80.00"),
                    "categories": ["veg"],
                    "expires_at": now + timedelta(days=180),
                    "usage_count": 34,
                    "usage_limit": 200,
                },
                {
                    "code": "WEEKEND30",
                    "title": "Rs 30 off above Rs 120",
                    "type": DiscountType.FLAT,
                    "value": Decimal("30.00"),
                    "cap": None,
                    "min_order": Decimal("120.00"),
                    "categories": ["veg"],
                    "expires_at": now + timedelta(days=180),
                    "usage_count": 8,
                    "usage_limit": 50,
                },
            ],
        },
        {
            "slug": "deccan-student-mess",
            "name": "Deccan Student Mess",
            "locality": "Deccan",
            "address": "Goodluck Chowk, Fergusson College Rd, Pune",
            "lat": 18.5196,
            "lng": 73.8419,
            "phone": "+91 98234 90876",
            "timings": "7:30 AM - 10:30 PM",
            "closes_at": "10:30 PM",
            "meal_plan": "Daily / Monthly",
            "about": "Fast-service student mess with veg and egg/chicken specials.",
            "is_open": True,
            "is_verified": True,
            "status": VerificationStatus.APPROVED,
            "dietary": DietaryPreference.NON_VEG,
            "thali_name": "Classic Student Thali",
            "original_price": Decimal("85.00"),
            "items": ["Chapati", "Rice", "Dal", "Egg Curry", "Onion Salad"],
            "coupons": [],
        },
        {
            "slug": "sahyadri-tiffin",
            "name": "Sahyadri Tiffin",
            "locality": "Deccan",
            "address": "Prabhat Road Lane 9, Deccan, Pune",
            "lat": 18.5112,
            "lng": 73.8351,
            "phone": "+91 97650 33445",
            "timings": "8:00 AM - 9:00 PM",
            "closes_at": "9:00 PM",
            "meal_plan": "Tiffin / Monthly Plan",
            "about": "Mild, low-oil steel-dabba tiffin service for working professionals.",
            "is_open": True,
            "is_verified": True,
            "status": VerificationStatus.APPROVED,
            "dietary": DietaryPreference.VEG,
            "thali_name": "Office Tiffin Box",
            "original_price": Decimal("65.00"),
            "items": ["Chapati", "Steamed Rice", "Moong Dal", "Mixed Sabzi", "Salad"],
            "coupons": [],
        },
        {
            "slug": "poona-jain-bhojanalay",
            "name": "Poona Jain Bhojanalay",
            "locality": "Deccan",
            "address": "Law College Road, Near Nal Stop, Pune",
            "lat": 18.5089,
            "lng": 73.8305,
            "phone": "+91 98501 77889",
            "timings": "11:00 AM - 9:15 PM",
            "closes_at": "9:15 PM",
            "meal_plan": "Daily / Monthly",
            "about": "Pure Jain kitchen preparing satvik meals without onion or garlic.",
            "is_open": True,
            "is_verified": True,
            "status": VerificationStatus.APPROVED,
            "dietary": DietaryPreference.JAIN,
            "thali_name": "Pure Jain Thali",
            "original_price": Decimal("95.00"),
            "items": ["Chapati", "Steamed Rice", "Yellow Dal", "Dudhi Sabzi", "Kachumber", "Buttermilk"],
            "coupons": [
                {
                    "code": "JAIN15",
                    "title": "15% off first thali (up to Rs 15)",
                    "type": DiscountType.PERCENT,
                    "value": Decimal("15.00"),
                    "cap": Decimal("15.00"),
                    "min_order": Decimal("80.00"),
                    "categories": ["jain"],
                    "expires_at": now + timedelta(days=120),
                    "usage_count": 12,
                    "usage_limit": 100,
                }
            ],
        },
        {
            "slug": "annapurna-poli-bhaji",
            "name": "Annapurna Poli Bhaji",
            "locality": "Shivajinagar",
            "address": "Jangli Maharaj Road, Shivajinagar, Pune",
            "lat": 18.5266,
            "lng": 73.8476,
            "phone": "+91 98229 55661",
            "timings": "12:00 PM - 3:00 PM, 7:00 PM - 9:30 PM",
            "closes_at": "Opens 12:00 PM",
            "meal_plan": "Daily / Takeaway",
            "about": "Traditional poli-bhaji kendra offering takeaway packs.",
            "is_open": False,
            "is_verified": False,
            "status": VerificationStatus.PENDING,
            "dietary": DietaryPreference.VEG,
            "thali_name": "Quick Poli Bhaji",
            "original_price": Decimal("60.00"),
            "items": ["Chapati", "Rice", "Dal", "Usal"],
            "coupons": [
                {
                    "code": "FULLUP",
                    "title": "Rs 10 off (Limit reached)",
                    "type": DiscountType.FLAT,
                    "value": Decimal("10.00"),
                    "cap": None,
                    "min_order": Decimal("50.00"),
                    "categories": ["veg"],
                    "expires_at": now + timedelta(days=90),
                    "usage_count": 50,
                    "usage_limit": 50,
                }
            ],
        },
    ]

    result: dict[str, tuple[Mess, Thali]] = {}
    for spec in specs:
        mess = db.scalar(select(Mess).where(Mess.slug == spec["slug"]))
        if mess is None:
            mess = Mess(
                slug=spec["slug"],
                owner_id=owner.id,
                region_id=region.id,
                name=spec["name"],
                locality=spec["locality"],
                address=spec["address"],
                lat=spec["lat"],
                lng=spec["lng"],
                phone=spec["phone"],
                timings=spec["timings"],
                closes_at=spec["closes_at"],
                meal_plan=spec["meal_plan"],
                about=spec["about"],
                thumbnail_url="/images/thali-hero.jpg",
                hero_images=["/images/mess-hall.jpg", "/images/thali-hero.jpg"],
                is_open=spec["is_open"],
                is_verified=spec["is_verified"],
                verification_status=spec["status"],
                qr_token_secret=secrets.token_hex(24),
            )
            db.add(mess)
            db.flush()

            thali = Thali(
                mess_id=mess.id,
                name=spec["thali_name"],
                dietary_preference=spec["dietary"],
                original_price=spec["original_price"],
                description=f"Signature {spec['thali_name']} at {spec['name']}",
                is_available=True,
                is_signature=True,
            )
            db.add(thali)
            db.flush()

            for item_name in spec["items"]:
                menu_item = MenuItem(
                    mess_id=mess.id,
                    name=item_name,
                    dietary_preference=spec["dietary"],
                    is_available=True,
                )
                db.add(menu_item)
                db.flush()
                db.add(ThaliItem(thali_id=thali.id, menu_item_id=menu_item.id))

            for day_idx in range(7):
                for slot, window in [
                    (MealSlotType.LUNCH, "12:00 - 3:00 PM"),
                    (MealSlotType.DINNER, "7:00 - 9:30 PM"),
                ]:
                    db.add(
                        WeeklyMenuEntry(
                            mess_id=mess.id,
                            thali_id=thali.id,
                            day_of_week=day_idx,
                            meal_slot=slot,
                            time_window=window,
                            dietary_preference=spec["dietary"],
                            items_summary=list(spec["items"]),
                            quantity_note="Standard homestyle portion",
                        )
                    )

            for c in spec["coupons"]:
                db.add(
                    Coupon(
                        mess_id=mess.id,
                        code=c["code"],
                        title=c["title"],
                        discount_type=c["type"],
                        discount_value=c["value"],
                        max_discount_cap=c["cap"],
                        min_order_value=c["min_order"],
                        applicable_categories=c["categories"],
                        expires_at=c["expires_at"],
                        usage_count=c["usage_count"],
                        usage_limit=c["usage_limit"],
                        per_customer_limit=2,
                        is_active=True,
                    )
                )
        else:
            thali = db.scalar(
                select(Thali).where(Thali.mess_id == mess.id, Thali.is_signature.is_(True))
            )
            assert thali is not None

        result[spec["slug"]] = (mess, thali)

    return result


def seed_database(db: Session) -> dict[str, int]:
    """Seed realistic regional records idempotently and return summary counts."""
    now = datetime.now(timezone.utc)
    today = date.today()

    region = _get_or_create_region(db)

    customer1 = _get_or_create_user(
        db,
        full_name="Aarav Deshmukh",
        email="customer@nearbite.dev",
        phone="+919823000101",
        role=UserRole.CUSTOMER,
        dietary=DietaryPreference.VEG,
    )
    customer2 = _get_or_create_user(
        db,
        full_name="Sneha Kulkarni",
        email="diner2@nearbite.dev",
        phone="+919823000102",
        role=UserRole.CUSTOMER,
        dietary=DietaryPreference.VEG,
    )
    customer3 = _get_or_create_user(
        db,
        full_name="Pranav Shah",
        email="diner3@nearbite.dev",
        phone="+919823000103",
        role=UserRole.CUSTOMER,
        dietary=DietaryPreference.JAIN,
    )
    owner = _get_or_create_user(
        db,
        full_name="Sunita Pawar",
        email="owner@nearbite.dev",
        phone="+919823000201",
        role=UserRole.OWNER,
    )
    admin = _get_or_create_user(
        db,
        full_name="Vikram Joshi",
        email="admin@nearbite.dev",
        phone="+919823000301",
        role=UserRole.ADMIN,
        region_id=region.id,
    )

    catalog = _seed_mess_catalog(db, owner=owner, region=region, now=now)
    aai_mess, aai_thali = catalog["aai-mess"]
    shivneri_mess, shivneri_thali = catalog["shivneri-mess"]
    jain_mess, jain_thali = catalog["poona-jain-bhojanalay"]
    deccan_mess, _ = catalog["deccan-student-mess"]

    # Seed activity rows once (guarded by checking existing records)
    if db.scalar(select(Order.id).limit(1)) is None:
        near20 = db.scalar(select(Coupon).where(Coupon.code == "NEAR20"))
        jain15 = db.scalar(select(Coupon).where(Coupon.code == "JAIN15"))
        order_aai = Order(
            customer_id=customer1.id,
            mess_id=aai_mess.id,
            thali_id=aai_thali.id,
            coupon_id=near20.id if near20 else None,
            original_price=Decimal("100.00"),
            discount_amount=Decimal("20.00"),
            fee_amount=Decimal("0.00"),
            final_price=Decimal("80.00"),
            status=OrderStatus.COMPLETED,
            payment_status=PaymentStatus.PAID,
            created_at=now - timedelta(days=1),
        )
        order_shivneri = Order(
            customer_id=customer2.id,
            mess_id=shivneri_mess.id,
            thali_id=shivneri_thali.id,
            original_price=Decimal("70.00"),
            discount_amount=Decimal("0.00"),
            fee_amount=Decimal("0.00"),
            final_price=Decimal("70.00"),
            status=OrderStatus.COMPLETED,
            payment_status=PaymentStatus.PAID,
            created_at=now - timedelta(days=2),
        )
        order_jain = Order(
            customer_id=customer3.id,
            mess_id=jain_mess.id,
            thali_id=jain_thali.id,
            coupon_id=jain15.id if jain15 else None,
            original_price=Decimal("95.00"),
            discount_amount=Decimal("14.00"),
            fee_amount=Decimal("0.00"),
            final_price=Decimal("81.00"),
            status=OrderStatus.COMPLETED,
            payment_status=PaymentStatus.PAID,
            created_at=now - timedelta(days=1),
        )
        db.add_all([order_aai, order_shivneri, order_jain])
        db.flush()

        if near20 is not None:
            db.add(
                CouponRedemption(
                    coupon_id=near20.id,
                    user_id=customer1.id,
                    order_id=order_aai.id,
                    discount_amount=Decimal("20.00"),
                )
            )
        if jain15 is not None:
            db.add(
                CouponRedemption(
                    coupon_id=jain15.id,
                    user_id=customer3.id,
                    order_id=order_jain.id,
                    discount_amount=Decimal("14.00"),
                )
            )

        visit_aai = VerifiedVisit(
            customer_id=customer1.id,
            mess_id=aai_mess.id,
            qr_token_hash=hash_secret_value("seed-qr-aai-1", aai_mess.qr_token_secret),
        )
        visit_shivneri = VerifiedVisit(
            customer_id=customer2.id,
            mess_id=shivneri_mess.id,
            qr_token_hash=hash_secret_value("seed-qr-shivneri-1", shivneri_mess.qr_token_secret),
        )
        db.add_all([visit_aai, visit_shivneri])
        db.flush()

        db.add_all(
            [
                VerifiedReview(
                    customer_id=customer1.id,
                    mess_id=aai_mess.id,
                    order_id=order_aai.id,
                    visit_id=visit_aai.id,
                    taste=5,
                    hygiene=5,
                    quantity=4,
                    affordability=5,
                    overall=4.75,
                    comment="Generous portions and NEAR20 makes it super affordable.",
                ),
                VerifiedReview(
                    customer_id=customer2.id,
                    mess_id=shivneri_mess.id,
                    order_id=order_shivneri.id,
                    visit_id=visit_shivneri.id,
                    taste=5,
                    hygiene=4,
                    quantity=5,
                    affordability=5,
                    overall=4.75,
                    comment="Consistent home-style Maharashtrian thali.",
                ),
                VerifiedReview(
                    customer_id=customer3.id,
                    mess_id=jain_mess.id,
                    order_id=order_jain.id,
                    taste=5,
                    hygiene=5,
                    quantity=4,
                    affordability=4,
                    overall=4.5,
                    comment="Clean satvik Jain kitchen.",
                ),
            ]
        )

        db.add(
            Subscription(
                customer_id=customer1.id,
                mess_id=aai_mess.id,
                thali_id=aai_thali.id,
                plan_type=SubscriptionPlan.MONTHLY,
                status=SubscriptionStatus.ACTIVE,
                start_date=today - timedelta(days=5),
                end_date=today + timedelta(days=25),
                price_per_cycle=Decimal("2400.00"),
            )
        )
        db.add(Favourite(customer_id=customer1.id, mess_id=aai_mess.id))
        db.add(
            Complaint(
                customer_id=customer2.id,
                mess_id=deccan_mess.id,
                category="quantity",
                description="Lunch sabzi katori was smaller than usual during peak rush.",
                status=ComplaintStatus.OPEN,
            )
        )
        db.add(
            Notification(
                user_id=customer1.id,
                notification_type="offer",
                title="NEAR20 active at Aai Mess",
                body="Special Home Thali drops from Rs 100 to Rs 80 with NEAR20.",
                is_read=False,
            )
        )
        db.add_all(
            [
                InventoryItem(
                    mess_id=aai_mess.id,
                    name="Toor Dal",
                    quantity=4.0,
                    unit="kg",
                    reorder_threshold=5.0,  # Low stock example
                ),
                InventoryItem(
                    mess_id=aai_mess.id,
                    name="Wheat Flour",
                    quantity=25.0,
                    unit="kg",
                    reorder_threshold=10.0,
                ),
            ]
        )
        db.add_all(
            [
                DailyExpense(
                    mess_id=aai_mess.id,
                    category="vegetables",
                    amount=Decimal("1250.00"),
                    note="Morning market batch",
                    expense_date=today,
                ),
                DailyExpense(
                    mess_id=shivneri_mess.id,
                    category="gas",
                    amount=Decimal("900.00"),
                    note="Commercial cylinder refill",
                    expense_date=today,
                ),
            ]
        )
        db.add(
            PendingChangeProposal(
                mess_id=aai_mess.id,
                owner_id=owner.id,
                source_type=ProposalSourceType.TEXT,
                raw_command="Add gulab jamun to Friday lunch special thali",
                detected_action="add_menu_item",
                payload_json={"name": "Gulab Jamun", "slot": "lunch", "day": "fri"},
                before_state_json={"items": ["Chapati", "Steamed Rice", "Dal Fry", "Paneer Matar", "Salad", "Curd"]},
                after_state_json={"items": ["Chapati", "Steamed Rice", "Dal Fry", "Paneer Matar", "Salad", "Curd", "Gulab Jamun"]},
                uncertainty_flags_json=[],
                status=ProposalStatus.PENDING,
            )
        )
        db.add(
            AuditLog(
                actor_id=admin.id,
                mess_id=aai_mess.id,
                action="mess_verification_approved",
                entity_type="mess",
                entity_id=str(aai_mess.id),
                before_state_json={"verification_status": "pending", "is_verified": False},
                after_state_json={"verification_status": "approved", "is_verified": True},
            )
        )

    db.commit()

    return {
        "regions": len(db.scalars(select(Region.id)).all()),
        "users": len(db.scalars(select(User.id)).all()),
        "messes": len(db.scalars(select(Mess.id)).all()),
        "thalis": len(db.scalars(select(Thali.id)).all()),
        "coupons": len(db.scalars(select(Coupon.id)).all()),
        "orders": len(db.scalars(select(Order.id)).all()),
        "verified_reviews": len(db.scalars(select(VerifiedReview.id)).all()),
        "audit_logs": len(db.scalars(select(AuditLog.id)).all()),
    }


def main() -> None:
    init_db()
    with SessionLocal() as db:
        summary = seed_database(db)
    print("NearBite dev seed complete:", summary)


if __name__ == "__main__":
    main()
