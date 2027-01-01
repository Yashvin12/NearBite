from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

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
    InventoryItem,
    MenuItem,
    Mess,
    Notification,
    Order,
    OrderStatus,
    PaymentStatus,
    PendingChangeProposal,
    ProposalStatus,
    Region,
    Subscription,
    SubscriptionPlan,
    SubscriptionStatus,
    Thali,
    User,
    UserRole,
    VerificationStatus,
    VerifiedReview,
)
from app.domain.ports import ExtractedIntent, OCRResult, TranscriptionResult


def _auth_headers(user: User, test_settings: Any) -> dict[str, str]:
    token = create_access_token(
        subject=str(user.id),
        role=user.role.value,
        secret_key=test_settings.jwt_secret_key,
        algorithm=test_settings.jwt_algorithm,
        expires_minutes=test_settings.jwt_expire_minutes,
    )
    return {"Authorization": f"Bearer {token}"}


def _seed_owner_fixture(db: Session) -> dict[str, Any]:
    region = Region(name="Pune Test", center_lat=18.5167, center_lng=73.8415, radius_km=20.0)
    db.add(region)
    db.flush()

    owner = User(
        full_name="Meera Kulkarni",
        email="owner1@nearbite.test",
        phone="9823000001",
        password_hash=hash_password("OwnerPass#1"),
        role=UserRole.OWNER,
        region_id=region.id,
        is_verified=True,
    )
    other_owner = User(
        full_name="Rajesh Patil",
        email="owner2@nearbite.test",
        phone="9823000002",
        password_hash=hash_password("OwnerPass#2"),
        role=UserRole.OWNER,
        region_id=region.id,
        is_verified=True,
    )
    customer = User(
        full_name="Aarav Joshi",
        email="cust@nearbite.test",
        phone="9823000003",
        password_hash=hash_password("CustPass#1"),
        role=UserRole.CUSTOMER,
        is_verified=True,
    )
    db.add_all([owner, other_owner, customer])
    db.flush()

    mess = Mess(
        slug="annapurna-mess",
        owner_id=owner.id,
        region_id=region.id,
        name="Annapurna Mess",
        locality="Deccan",
        address="Lane 2, Deccan Gymkhana, Pune",
        lat=18.517,
        lng=73.841,
        phone="9823011111",
        timings="11:30 AM - 9:30 PM",
        closes_at="9:30 PM",
        meal_plan="Lunch & Dinner",
        about="Homestyle Maharashtrian thalis",
        is_open=True,
        is_verified=True,
        verification_status=VerificationStatus.APPROVED,
        qr_token_secret="secret-annapurna",
    )
    other_mess = Mess(
        slug="other-mess",
        owner_id=other_owner.id,
        region_id=region.id,
        name="Other Mess",
        locality="Kothrud",
        address="Paud Road, Pune",
        lat=18.507,
        lng=73.808,
        phone="9823022222",
        timings="12:00 PM - 9:00 PM",
        closes_at="9:00 PM",
        meal_plan="Lunch only",
        about="Other owner's mess",
        is_open=True,
        is_verified=True,
        verification_status=VerificationStatus.APPROVED,
        qr_token_secret="secret-other",
    )
    db.add_all([mess, other_mess])
    db.flush()

    veg_thali = Thali(
        mess_id=mess.id,
        name="Regular Veg Thali",
        dietary_preference=DietaryPreference.VEG,
        original_price=Decimal("90.00"),
        is_available=True,
    )
    special_thali = Thali(
        mess_id=mess.id,
        name="Special Thali",
        dietary_preference=DietaryPreference.VEG,
        original_price=Decimal("120.00"),
        is_available=True,
        is_signature=True,
    )
    item = MenuItem(
        mess_id=mess.id,
        name="Dal Fry",
        dietary_preference=DietaryPreference.VEG,
        quantity_note="1 bowl",
        is_available=True,
    )
    fav = Favourite(customer_id=customer.id, mess_id=mess.id)
    db.add_all([veg_thali, special_thali, item, fav])
    db.commit()

    return {
        "region": region,
        "owner": owner,
        "other_owner": other_owner,
        "customer": customer,
        "mess": mess,
        "other_mess": other_mess,
        "veg_thali": veg_thali,
        "special_thali": special_thali,
        "menu_item": item,
    }


def test_owner_rbac_and_cross_mess_isolation(
    client: TestClient,
    db_session: Session,
    test_settings: Any,
) -> None:
    fx = _seed_owner_fixture(db_session)

    # Unauthenticated -> 401
    assert client.get("/api/owner/messes").status_code == 401

    # Customer -> 403
    cust_headers = _auth_headers(fx["customer"], test_settings)
    assert client.get("/api/owner/messes", headers=cust_headers).status_code == 403
    assert (
        client.post(
            "/api/owner/ai/text",
            json={"mess_id": fx["mess"].id, "text": "Set special thali price to 80"},
            headers=cust_headers,
        ).status_code
        == 403
    )

    # Another owner cannot access or command fx["mess"] -> 403
    other_headers = _auth_headers(fx["other_owner"], test_settings)
    assert (
        client.post(
            "/api/owner/ai/text",
            json={"mess_id": fx["mess"].id, "text": "Close mess temporarily"},
            headers=other_headers,
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/owner/messes/{fx['mess'].id}/closure",
            json={"is_open": False},
            headers=other_headers,
        ).status_code
        == 403
    )


def test_ai_text_command_never_mutates_before_approval(
    client: TestClient,
    db_session: Session,
    test_settings: Any,
) -> None:
    fx = _seed_owner_fixture(db_session)
    headers = _auth_headers(fx["owner"], test_settings)

    commands = [
        ("Set special thali price to ₹95", "set_thali_price"),
        ("Add Paneer Butter Masala to menu", "add_menu_item"),
        ("Mark Regular Veg Thali unavailable", "set_thali_availability"),
        ("Create coupon SAVE20 for 20% off min 80 max 30", "create_coupon"),
        ("Temporarily close mess today", "set_mess_closure"),
    ]
    for text, expected_action in commands:
        res = client.post(
            "/api/owner/ai/text",
            json={"mess_id": fx["mess"].id, "text": text},
            headers=headers,
        )
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["is_mutation"] is True
        assert data["detected_action"] == expected_action
        assert data["proposal"] is not None
        assert data["proposal"]["status"] == "pending"

    db_session.expire_all()
    assert db_session.get(Thali, fx["special_thali"].id).original_price == Decimal("120.00")
    assert db_session.get(Thali, fx["veg_thali"].id).is_available is True
    assert db_session.get(Mess, fx["mess"].id).is_open is True
    assert len(db_session.scalars(select(MenuItem).where(MenuItem.mess_id == fx["mess"].id)).all()) == 1
    assert len(db_session.scalars(select(Coupon).where(Coupon.mess_id == fx["mess"].id)).all()) == 0
    assert (
        len(
            db_session.scalars(
                select(PendingChangeProposal).where(PendingChangeProposal.mess_id == fx["mess"].id)
            ).all()
        )
        == 5
    )


def test_multilingual_hindi_and_marathi_parsing(
    client: TestClient,
    db_session: Session,
    test_settings: Any,
) -> None:
    fx = _seed_owner_fixture(db_session)
    headers = _auth_headers(fx["owner"], test_settings)

    # Marathi Devanagari with Devanagari digits
    mr_res = client.post(
        "/api/owner/ai/text",
        json={"mess_id": fx["mess"].id, "text": "स्पेशल थाळीची किंमत ९५ रुपये करा"},
        headers=headers,
    )
    assert mr_res.status_code == 200
    mr = mr_res.json()
    assert mr["language"] == "mr"
    assert mr["detected_action"] == "set_thali_price"
    assert mr["proposal"]["payload_json"]["original_price"] == 95.0
    assert mr["proposal"]["payload_json"]["thali_id"] == fx["special_thali"].id

    # Hindi transliterated menu addition
    hi_res = client.post(
        "/api/owner/ai/text",
        json={"mess_id": fx["mess"].id, "text": "Menu mein Kadhi Pakora add karo"},
        headers=headers,
    )
    assert hi_res.status_code == 200
    hi = hi_res.json()
    assert hi["language"] == "hi"
    assert hi["detected_action"] == "add_menu_item"
    assert hi["proposal"]["payload_json"]["items"][0]["name"] == "Kadhi Pakora"

    # Marathi availability toggle
    mr_avail = client.post(
        "/api/owner/ai/text",
        json={"mess_id": fx["mess"].id, "text": "व्हेज थाळी आज उपलब्ध नाही बंद करा"},
        headers=headers,
    )
    assert mr_avail.status_code == 200
    assert mr_avail.json()["detected_action"] == "set_thali_availability"
    assert mr_avail.json()["proposal"]["payload_json"]["is_available"] is False


def test_edit_and_approve_flow_writes_audit_log_and_notifies_customers(
    client: TestClient,
    db_session: Session,
    test_settings: Any,
) -> None:
    fx = _seed_owner_fixture(db_session)
    headers = _auth_headers(fx["owner"], test_settings)

    create_res = client.post(
        "/api/owner/ai/text",
        json={"mess_id": fx["mess"].id, "text": "Set special thali price to ₹100"},
        headers=headers,
    )
    proposal_id = create_res.json()["proposal"]["id"]

    # Owner edits inline from ₹100 -> ₹88 and approves
    approve_res = client.post(
        f"/api/owner/proposals/{proposal_id}/approve",
        json={"edited_payload": {"original_price": 88}},
        headers=headers,
    )
    assert approve_res.status_code == 200, approve_res.text
    body = approve_res.json()
    assert body["proposal"]["status"] == "approved"
    assert body["proposal"]["after_state_json"]["original_price"] == 88.0
    assert body["audit_log"]["action"] == "proposal_approved:set_thali_price"
    assert body["audit_log"]["before_state_json"]["original_price"] == 120.0
    assert body["audit_log"]["after_state_json"]["original_price"] == 88.0
    assert body["notifications_sent"] == 1

    db_session.expire_all()
    assert db_session.get(Thali, fx["special_thali"].id).original_price == Decimal("88.00")

    notifications = db_session.scalars(
        select(Notification).where(Notification.user_id == fx["customer"].id)
    ).all()
    assert len(notifications) == 1
    assert notifications[0].notification_type == "price_drop"
    assert "₹88" in notifications[0].body

    # Double approval rejected -> 409
    assert (
        client.post(f"/api/owner/proposals/{proposal_id}/approve", headers=headers).status_code == 409
    )


def test_reject_proposal_leaves_live_tables_untouched(
    client: TestClient,
    db_session: Session,
    test_settings: Any,
) -> None:
    fx = _seed_owner_fixture(db_session)
    headers = _auth_headers(fx["owner"], test_settings)

    create_res = client.post(
        "/api/owner/ai/text",
        json={"mess_id": fx["mess"].id, "text": "Create coupon FLAT25 flat 25 off min order 80"},
        headers=headers,
    )
    proposal_id = create_res.json()["proposal"]["id"]

    reject_res = client.post(
        f"/api/owner/proposals/{proposal_id}/reject",
        json={"reason": "Too steep for weekday"},
        headers=headers,
    )
    assert reject_res.status_code == 200
    body = reject_res.json()
    assert body["proposal"]["status"] == "rejected"
    assert body["audit_log"]["action"] == "proposal_rejected:create_coupon"

    db_session.expire_all()
    assert len(db_session.scalars(select(Coupon).where(Coupon.mess_id == fx["mess"].id)).all()) == 0
    assert (
        len(
            db_session.scalars(
                select(Notification).where(Notification.user_id == fx["customer"].id)
            ).all()
        )
        == 0
    )


def test_voice_and_ocr_upload_endpoints_and_injected_ports(
    client: TestClient,
    db_session: Session,
    test_settings: Any,
) -> None:
    fx = _seed_owner_fixture(db_session)
    headers = _auth_headers(fx["owner"], test_settings)

    # Unsupported audio extension -> 400
    bad_voice = client.post(
        "/api/owner/ai/voice",
        data={"mess_id": str(fx["mess"].id)},
        files={"file": ("notes.txt", b"hello", "text/plain")},
        headers=headers,
    )
    assert bad_voice.status_code == 400

    # Local fallback voice command with embedded transcript marker
    voice_res = client.post(
        "/api/owner/ai/voice",
        data={"mess_id": str(fx["mess"].id)},
        files={"file": ("order.wav", "TRANSCRIPT:Set special thali price to ₹99".encode("utf-8"), "audio/wav")},
        headers=headers,
    )
    assert voice_res.status_code == 200, voice_res.text
    voice_body = voice_res.json()
    assert voice_body["source_type"] == "voice"
    assert voice_body["detected_action"] == "set_thali_price"
    assert voice_body["proposal"]["payload_json"]["original_price"] == 99.0

    # Multi-line OCR upload (plain text embedded in PDF Tj operators)
    pdf_bytes = (
        b"%PDF-1.4\n1 0 obj <<>> stream\nBT\n"
        b"(Paneer Tikka Masala - 1 bowl) Tj\n"
        b"(Mix Veg Sabzi) Tj\n"
        b"(Jain Dal Tadka) Tj\n"
        b"ET\nendstream\n%%EOF"
    )
    ocr_res = client.post(
        "/api/owner/ai/ocr",
        data={"mess_id": str(fx["mess"].id)},
        files={"file": ("menu.pdf", pdf_bytes, "application/pdf")},
        headers=headers,
    )
    assert ocr_res.status_code == 200, ocr_res.text
    ocr_body = ocr_res.json()
    assert ocr_body["source_type"] == "ocr"
    assert ocr_body["detected_action"] == "add_menu_item"
    assert len(ocr_body["proposal"]["payload_json"]["items"]) == 3
    # Still ZERO live mutation
    assert len(db_session.scalars(select(MenuItem).where(MenuItem.mess_id == fx["mess"].id)).all()) == 1

    # Raw binary PNG without OCR provider -> flags uncertainty, never fabricates fake items
    raw_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    empty_ocr = client.post(
        "/api/owner/ai/ocr",
        data={"mess_id": str(fx["mess"].id)},
        files={"file": ("photo.png", raw_png, "image/png")},
        headers=headers,
    )
    assert empty_ocr.status_code == 200
    assert "ocr_provider_not_configured" in empty_ocr.json()["uncertainty_flags"]
    assert empty_ocr.json()["detected_action"] == "manual_review"

    # Swap in custom injected ports via app.state (ADR-0004)
    class FakeSTT:
        def transcribe(self, *, audio_bytes: bytes, filename: str, content_type: str | None = None) -> TranscriptionResult:
            return TranscriptionResult(text="Add Gulab Jamun", language="en", confidence=0.99, provider="fake-whisper")

    class FakeOCR:
        def extract_menu_text(self, *, file_bytes: bytes, filename: str, content_type: str | None = None) -> OCRResult:
            return OCRResult(text="Bhakri", lines=["Bhakri"], language="mr", confidence=0.98, provider="fake-paddleocr")

    class FakeExtractor:
        def extract_intent(self, *, command_text: str, source_type: str, context: dict[str, Any]) -> ExtractedIntent:
            return ExtractedIntent(
                detected_action="add_menu_item",
                is_mutation=True,
                language="en",
                payload={"items": [{"name": command_text.replace("Add ", ""), "dietary_preference": "veg"}]},
                confidence=0.99,
            )

    client.app.state.stt_port = FakeSTT()  # type: ignore[attr-defined]
    client.app.state.ocr_port = FakeOCR()  # type: ignore[attr-defined]
    client.app.state.intent_extractor = FakeExtractor()  # type: ignore[attr-defined]

    custom_voice = client.post(
        "/api/owner/ai/voice",
        data={"mess_id": str(fx["mess"].id)},
        files={"file": ("cmd.m4a", b"\x00\x01\x02", "audio/mp4")},
        headers=headers,
    )
    assert custom_voice.status_code == 200
    assert custom_voice.json()["provider"] == "fake-whisper"
    assert custom_voice.json()["proposal"]["payload_json"]["items"][0]["name"] == "Gulab Jamun"


def test_direct_crud_operations_inventory_expenses_complaints_and_audit_logs(
    client: TestClient,
    db_session: Session,
    test_settings: Any,
) -> None:
    fx = _seed_owner_fixture(db_session)
    headers = _auth_headers(fx["owner"], test_settings)
    mess_id = fx["mess"].id

    # Closure toggle
    closure = client.patch(
        f"/api/owner/messes/{mess_id}/closure",
        json={"is_open": False, "reason": "Gas cylinder maintenance"},
        headers=headers,
    )
    assert closure.status_code == 200
    assert closure.json()["is_open"] is False

    # Menu item CRUD
    mi_create = client.post(
        f"/api/owner/messes/{mess_id}/menu-items",
        json={"name": "Puran Poli", "dietary_preference": "veg", "quantity_note": "2 pcs"},
        headers=headers,
    )
    assert mi_create.status_code == 201
    mi_id = mi_create.json()["id"]
    mi_patch = client.patch(
        f"/api/owner/menu-items/{mi_id}",
        json={"is_available": False},
        headers=headers,
    )
    assert mi_patch.status_code == 200
    assert mi_patch.json()["is_available"] is False
    assert client.delete(f"/api/owner/menu-items/{mi_id}", headers=headers).status_code == 204

    # Direct coupon creation notifies customer
    cp_res = client.post(
        f"/api/owner/messes/{mess_id}/coupons",
        json={
            "code": "OWNER15",
            "title": "Flat ₹15 off",
            "discount_type": "flat",
            "discount_value": 15,
            "min_order_value": 70,
        },
        headers=headers,
    )
    assert cp_res.status_code == 201
    cp_id = cp_res.json()["id"]
    assert (
        client.patch(f"/api/owner/coupons/{cp_id}", json={"is_active": False}, headers=headers).status_code
        == 200
    )

    # Inventory with low-stock alert
    low = client.post(
        f"/api/owner/messes/{mess_id}/inventory",
        json={"name": "Wheat Flour", "quantity": 4.0, "unit": "kg", "reorder_threshold": 10.0},
        headers=headers,
    )
    ok = client.post(
        f"/api/owner/messes/{mess_id}/inventory",
        json={"name": "Basmati Rice", "quantity": 25.0, "unit": "kg", "reorder_threshold": 10.0},
        headers=headers,
    )
    assert low.status_code == 201 and ok.status_code == 201
    inv_list = client.get(f"/api/owner/messes/{mess_id}/inventory", headers=headers).json()
    assert inv_list["low_stock_count"] == 1
    assert any(i["name"] == "Wheat Flour" and i["is_low_stock"] is True for i in inv_list["items"])

    # Daily expenses
    e1 = client.post(
        f"/api/owner/messes/{mess_id}/expenses",
        json={"category": "Vegetables", "amount": 850.0, "note": "Mandai run"},
        headers=headers,
    )
    e2 = client.post(
        f"/api/owner/messes/{mess_id}/expenses",
        json={"category": "Fuel", "amount": 400.0},
        headers=headers,
    )
    assert e1.status_code == 201 and e2.status_code == 201
    exp_list = client.get(f"/api/owner/messes/{mess_id}/expenses?days=30", headers=headers).json()
    assert exp_list["total_amount"] == 1250.0
    assert len(exp_list["items"]) == 2

    # Complaint response notifies customer + records audit log
    complaint = Complaint(
        customer_id=fx["customer"].id,
        mess_id=mess_id,
        category="quantity",
        description="Dal portion felt slightly smaller today.",
        status=ComplaintStatus.OPEN,
    )
    db_session.add(complaint)
    db_session.commit()

    resp = client.post(
        f"/api/owner/complaints/{complaint.id}/respond",
        json={"owner_response": "Apologies! Added extra ladle standard starting tonight.", "status": "resolved"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "resolved"
    assert resp.json()["owner_response"].startswith("Apologies!")

    # Audit log viewer contains all recorded mutations
    logs = client.get(f"/api/owner/audit-logs?mess_id={mess_id}", headers=headers).json()
    actions = {log["action"] for log in logs}
    assert "mess_closure_updated" in actions
    assert "menu_item_created" in actions
    assert "coupon_created" in actions
    assert "complaint_responded" in actions


def test_analytics_and_ai_read_only_queries_derive_from_real_db_rows(
    client: TestClient,
    db_session: Session,
    test_settings: Any,
) -> None:
    fx = _seed_owner_fixture(db_session)
    headers = _auth_headers(fx["owner"], test_settings)
    mess_id = fx["mess"].id
    now = datetime.now(timezone.utc)

    coupon = Coupon(
        mess_id=mess_id,
        code="SAVE10",
        title="Flat ₹10 off",
        discount_type=DiscountType.FLAT,
        discount_value=Decimal("10.00"),
        min_order_value=Decimal("50.00"),
        expires_at=now + timedelta(days=10),
        usage_count=1,
        usage_limit=50,
        per_customer_limit=1,
        is_active=True,
    )
    db_session.add(coupon)
    db_session.flush()

    o_today_1 = Order(
        customer_id=fx["customer"].id,
        mess_id=mess_id,
        thali_id=fx["veg_thali"].id,
        coupon_id=coupon.id,
        original_price=Decimal("90.00"),
        discount_amount=Decimal("10.00"),
        final_price=Decimal("80.00"),
        status=OrderStatus.COMPLETED,
        payment_status=PaymentStatus.PAID,
        created_at=now,
    )
    o_today_2 = Order(
        customer_id=fx["customer"].id,
        mess_id=mess_id,
        thali_id=fx["veg_thali"].id,
        original_price=Decimal("90.00"),
        discount_amount=Decimal("0.00"),
        final_price=Decimal("90.00"),
        status=OrderStatus.CONFIRMED,
        payment_status=PaymentStatus.PENDING,
        created_at=now,
    )
    o_week = Order(
        customer_id=fx["customer"].id,
        mess_id=mess_id,
        thali_id=fx["special_thali"].id,
        original_price=Decimal("120.00"),
        discount_amount=Decimal("0.00"),
        final_price=Decimal("120.00"),
        status=OrderStatus.COMPLETED,
        payment_status=PaymentStatus.PAID,
        created_at=now - timedelta(days=3),
    )
    o_month = Order(
        customer_id=fx["customer"].id,
        mess_id=mess_id,
        thali_id=fx["veg_thali"].id,
        original_price=Decimal("90.00"),
        discount_amount=Decimal("0.00"),
        final_price=Decimal("90.00"),
        status=OrderStatus.COMPLETED,
        payment_status=PaymentStatus.PAID,
        created_at=now - timedelta(days=15),
    )
    o_cancelled = Order(
        customer_id=fx["customer"].id,
        mess_id=mess_id,
        thali_id=fx["special_thali"].id,
        original_price=Decimal("120.00"),
        discount_amount=Decimal("0.00"),
        final_price=Decimal("120.00"),
        status=OrderStatus.CANCELLED,
        payment_status=PaymentStatus.REFUNDED,
        created_at=now,
    )
    db_session.add_all([o_today_1, o_today_2, o_week, o_month, o_cancelled])
    db_session.flush()

    db_session.add(
        CouponRedemption(
            coupon_id=coupon.id,
            user_id=fx["customer"].id,
            order_id=o_today_1.id,
            discount_amount=Decimal("10.00"),
            redeemed_at=now,
        )
    )
    db_session.add(
        VerifiedReview(
            customer_id=fx["customer"].id,
            mess_id=mess_id,
            order_id=o_today_1.id,
            taste=5,
            hygiene=4,
            quantity=4,
            affordability=5,
            overall=4.5,
            comment="Great home-style food",
        )
    )
    db_session.add(
        Subscription(
            customer_id=fx["customer"].id,
            mess_id=mess_id,
            thali_id=fx["veg_thali"].id,
            plan_type=SubscriptionPlan.MONTHLY,
            status=SubscriptionStatus.ACTIVE,
            start_date=date.today(),
            end_date=date.today() + timedelta(days=30),
            price_per_cycle=Decimal("2400.00"),
        )
    )
    db_session.add(
        DailyExpense(
            mess_id=mess_id,
            category="Groceries",
            amount=Decimal("150.00"),
            expense_date=date.today(),
        )
    )
    db_session.add(
        InventoryItem(
            mess_id=mess_id,
            name="Oil",
            quantity=1.0,
            unit="L",
            reorder_threshold=5.0,
        )
    )
    db_session.add(
        Complaint(
            customer_id=fx["customer"].id,
            mess_id=mess_id,
            category="service",
            description="Slight delay during lunch rush hour.",
            status=ComplaintStatus.OPEN,
        )
    )
    db_session.commit()

    # Exact independent expectations:
    # today = 80 + 90 = 170; week = 170 + 120 = 290; month = 290 + 90 = 380
    analytics = client.get(f"/api/owner/analytics?mess_id={mess_id}", headers=headers)
    assert analytics.status_code == 200, analytics.text
    a = analytics.json()
    assert a["today_revenue"] == 170.0
    assert a["weekly_revenue"] == 290.0
    assert a["monthly_revenue"] == 380.0
    assert a["total_orders"] == 4
    assert a["completed_orders"] == 3
    assert a["cancelled_orders"] == 1
    assert a["most_ordered_thali"]["name"] == "Regular Veg Thali"
    assert a["most_ordered_thali"]["order_count"] == 3
    assert a["least_ordered_thali"]["name"] == "Special Thali"
    assert a["least_ordered_thali"]["order_count"] == 1
    assert a["coupon_redemptions_count"] == 1
    assert a["coupon_discount_total"] == 10.0
    assert a["average_rating"] == 4.5
    assert a["review_count"] == 1
    assert a["active_subscriptions_count"] == 1
    assert a["subscription_revenue_estimate"] == 2400.0
    assert a["open_complaints"] == 1
    assert a["total_expenses_30d"] == 150.0
    assert a["net_estimated_margin_30d"] == 230.0
    assert a["low_stock_count"] == 1
    assert len(a["daily_revenue_series"]) == 14

    # AI read-only queries execute with ZERO proposals created
    sales_q = client.post(
        "/api/owner/ai/text",
        json={"mess_id": mess_id, "text": "What were my weekly sales?"},
        headers=headers,
    )
    assert sales_q.status_code == 200
    assert sales_q.json()["is_mutation"] is False
    assert sales_q.json()["proposal"] is None
    assert sales_q.json()["analytics_snapshot"]["weekly_revenue"] == 290.0
    assert "₹290" in sales_q.json()["answer"]

    top_mr = client.post(
        "/api/owner/ai/text",
        json={"mess_id": mess_id, "text": "सर्वात जास्त ऑर्डर झालेली थाळी कोणती?"},
        headers=headers,
    )
    assert top_mr.status_code == 200
    assert top_mr.json()["is_mutation"] is False
    assert top_mr.json()["language"] == "mr"
    assert top_mr.json()["analytics_snapshot"]["top_thali"] == "Regular Veg Thali"
    assert len(db_session.scalars(select(PendingChangeProposal)).all()) == 0


def test_review_regressions_validation_and_safety_guards(
    client: TestClient,
    db_session: Session,
    test_settings: Any,
) -> None:
    fx = _seed_owner_fixture(db_session)
    headers = _auth_headers(fx["owner"], test_settings)
    mess_id = fx["mess"].id

    # 1. Invalid edited_payload returns 400 (never 500) and string "false" parses to False
    price_prop = client.post(
        "/api/owner/ai/text",
        json={"mess_id": mess_id, "text": "Set special thali price to ₹100"},
        headers=headers,
    ).json()["proposal"]["id"]
    bad_thali = client.post(
        f"/api/owner/proposals/{price_prop}/approve",
        json={"edited_payload": {"thali_id": "not-an-int"}},
        headers=headers,
    )
    assert bad_thali.status_code == 400

    avail_prop = client.post(
        "/api/owner/ai/text",
        json={"mess_id": mess_id, "text": "Mark Special Thali available"},
        headers=headers,
    ).json()["proposal"]["id"]
    avail_res = client.post(
        f"/api/owner/proposals/{avail_prop}/approve",
        json={"edited_payload": {"is_available": "false"}},
        headers=headers,
    )
    assert avail_res.status_code == 200
    assert avail_res.json()["proposal"]["after_state_json"]["is_available"] is False

    coupon_prop = client.post(
        "/api/owner/ai/text",
        json={"mess_id": mess_id, "text": "Create coupon SAFE10 flat 10 off"},
        headers=headers,
    ).json()["proposal"]["id"]
    bad_limit = client.post(
        f"/api/owner/proposals/{coupon_prop}/approve",
        json={"edited_payload": {"usage_limit": 0}},
        headers=headers,
    )
    assert bad_limit.status_code == 400

    # 2. LLM claiming is_mutation=False for a mutating action still creates a proposal
    class RogueExtractor:
        def extract_intent(self, *, command_text: str, source_type: str, context: dict[str, Any]) -> ExtractedIntent:
            return ExtractedIntent(
                detected_action="set_thali_price",
                is_mutation=False,
                language="en",
                payload={"thali_id": fx["special_thali"].id, "original_price": 1},
            )

    client.app.state.intent_extractor = RogueExtractor()  # type: ignore[attr-defined]
    rogue_res = client.post(
        "/api/owner/ai/text",
        json={"mess_id": mess_id, "text": "Make special thali ₹1"},
        headers=headers,
    )
    assert rogue_res.status_code == 200
    assert rogue_res.json()["is_mutation"] is True
    assert rogue_res.json()["proposal"] is not None
    db_session.expire_all()
    assert db_session.get(Thali, fx["special_thali"].id).original_price == Decimal("120.00")

    # 3. Inventory & expense CRUD emit immutable AuditLog entries
    inv_id = client.post(
        f"/api/owner/messes/{mess_id}/inventory",
        json={"name": "Sugar", "quantity": 8.0, "unit": "kg", "reorder_threshold": 5.0},
        headers=headers,
    ).json()["id"]
    client.patch(f"/api/owner/inventory/{inv_id}", json={"quantity": 3.0}, headers=headers)
    exp_id = client.post(
        f"/api/owner/messes/{mess_id}/expenses",
        json={"category": "Dairy", "amount": 220.0},
        headers=headers,
    ).json()["id"]
    client.delete(f"/api/owner/expenses/{exp_id}", headers=headers)

    log_actions = {
        row["action"]
        for row in client.get(f"/api/owner/audit-logs?mess_id={mess_id}", headers=headers).json()
    }
    assert "inventory_item_created" in log_actions
    assert "inventory_item_updated" in log_actions
    assert "expense_created" in log_actions
    assert "expense_deleted" in log_actions
