from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json

import httpx
from pydantic import ValidationError
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import create_access_token, hash_password
from app.db.models import (
    Coupon,
    DietaryPreference,
    DiscountType,
    MenuItem,
    Mess,
    Order,
    OrderStatus,
    PaymentStatus,
    PendingChangeProposal,
    ProposalStatus,
    Region,
    Thali,
    ThaliItem,
    User,
    UserRole,
    VerificationStatus,
)
from app.db.session import get_db
from app.domain.chatbot import (
    ChatbotError,
    LocalFallbackChatbotAdapter,
    N8nWebhookChatbotAdapter,
    build_chatbot_adapter,
)
from app.domain.ports import (
    ChatbotActorContext,
    ChatbotLocationContext,
    ChatbotMessageRequest,
)
from app.main import create_app


@dataclass(frozen=True)
class _World:
    owner: User
    owner_second_mess: Mess
    customer: User
    mess_veg: Mess
    thali_veg: Thali
    mess_nonveg: Mess
    coupon_veg: Coupon


def _bearer(user: User, settings: Settings) -> dict[str, str]:
    token = create_access_token(
        subject=str(user.id),
        role=user.role.value,
        secret_key=settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
        expires_minutes=30,
    )
    return {"Authorization": f"Bearer {token}"}


def _seed_world(db: Session) -> _World:
    now = datetime.now(timezone.utc)
    region = Region(name="Pune East", center_lat=18.5679, center_lng=73.9143, radius_km=20.0)
    owner = User(
        full_name="Owner Priya",
        email="priya@nearbite.dev",
        phone="+919822211111",
        password_hash=hash_password("Pass1234!"),
        role=UserRole.OWNER,
        is_verified=True,
    )
    customer = User(
        full_name="Rohan Customer",
        email="rohan@nearbite.dev",
        phone="+919822211112",
        password_hash=hash_password("Pass1234!"),
        role=UserRole.CUSTOMER,
        is_verified=True,
    )
    db.add_all([region, owner, customer])
    db.flush()

    mess_veg = Mess(
        owner_id=owner.id,
        region_id=region.id,
        slug="annapurna-viman-nagar",
        name="Annapurna Dining Hall",
        locality="Viman Nagar",
        address="Near Symbiosis Road, Viman Nagar",
        lat=18.5680,
        lng=73.9145,
        phone="+919822200100",
        timings="8:00 AM – 10:00 PM",
        closes_at="10:00 PM",
        meal_plan="Monthly & single thali",
        about="Homestyle vegetarian meals near Symbiosis.",
        is_open=True,
        is_verified=True,
        verification_status=VerificationStatus.APPROVED,
        qr_token_secret="qr-secret-veg-1",
    )
    owner_second_mess = Mess(
        owner_id=owner.id,
        region_id=region.id,
        slug="annapurna-express-kothrud",
        name="Annapurna Express",
        locality="Kothrud",
        address="Paud Road, Kothrud",
        lat=18.5074,
        lng=73.8077,
        phone="+919822200102",
        timings="9:00 AM – 9:30 PM",
        closes_at="9:30 PM",
        meal_plan="Single thali",
        about="Quick express veg thalis in Kothrud.",
        is_open=True,
        is_verified=True,
        verification_status=VerificationStatus.APPROVED,
        qr_token_secret="qr-secret-veg-2",
    )
    mess_nonveg = Mess(
        owner_id=owner.id,
        region_id=region.id,
        slug="spice-hub-deccan",
        name="Spice Hub Non-Veg",
        locality="Deccan",
        address="FC Road, Deccan",
        lat=18.5167,
        lng=73.8415,
        phone="+919822200101",
        timings="12:00 PM – 11:00 PM",
        closes_at="11:00 PM",
        meal_plan="Single thali",
        about="Spicy non-veg thalis on FC Road.",
        is_open=True,
        is_verified=True,
        verification_status=VerificationStatus.APPROVED,
        qr_token_secret="qr-secret-nv-1",
    )
    db.add_all([mess_veg, owner_second_mess, mess_nonveg])
    db.flush()

    items_veg = [
        MenuItem(mess_id=mess_veg.id, name="Dal Fry", dietary_preference=DietaryPreference.VEG, is_available=True),
        MenuItem(mess_id=mess_veg.id, name="Jeera Rice", dietary_preference=DietaryPreference.VEG, is_available=True),
        MenuItem(mess_id=mess_veg.id, name="3 Chapati", dietary_preference=DietaryPreference.VEG, is_available=True),
        MenuItem(mess_id=mess_veg.id, name="Paneer Bhurji", dietary_preference=DietaryPreference.VEG, is_available=True),
    ]
    item_nv = MenuItem(
        mess_id=mess_nonveg.id,
        name="Chicken Curry",
        dietary_preference=DietaryPreference.NON_VEG,
        is_available=True,
    )
    db.add_all([*items_veg, item_nv])
    db.flush()

    thali_veg = Thali(
        mess_id=mess_veg.id,
        name="Deluxe Veg Thali",
        dietary_preference=DietaryPreference.VEG,
        original_price=Decimal("100.00"),
        is_signature=True,
        is_available=True,
    )
    thali_nv = Thali(
        mess_id=mess_nonveg.id,
        name="Chicken Thali",
        dietary_preference=DietaryPreference.NON_VEG,
        original_price=Decimal("150.00"),
        is_signature=True,
        is_available=True,
    )
    db.add_all([thali_veg, thali_nv])
    db.flush()

    for it in items_veg:
        db.add(ThaliItem(thali_id=thali_veg.id, menu_item_id=it.id))
    db.add(ThaliItem(thali_id=thali_nv.id, menu_item_id=item_nv.id))

    coupon_veg = Coupon(
        mess_id=mess_veg.id,
        code="VEG20",
        title="₹20 off veg thali",
        discount_type=DiscountType.FLAT,
        discount_value=Decimal("20.00"),
        min_order_value=Decimal("80.00"),
        applicable_categories=["veg"],
        expires_at=now + timedelta(days=7),
        usage_limit=100,
        per_customer_limit=2,
        is_active=True,
    )
    db.add(coupon_veg)
    db.commit()
    return _World(
        owner=owner,
        owner_second_mess=owner_second_mess,
        customer=customer,
        mess_veg=mess_veg,
        thali_veg=thali_veg,
        mess_nonveg=mess_nonveg,
        coupon_veg=coupon_veg,
    )


def test_local_fallback_returns_real_db_messes_with_coupon_pricing(
    client: TestClient,
    db_session: Session,
) -> None:
    world = _seed_world(db_session)

    response = client.post(
        "/api/chatbot/message",
        json={
            "message": "find the best veg mess in Viman Nagar under 90",
            "session_id": "sess-local-1",
            "locality": "Viman Nagar",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["session_id"] == "sess-local-1"
    assert body["source"] == "local_fallback"
    assert body["is_mock_data"] is False
    assert isinstance(body["reply"], str) and body["reply"].strip()
    assert len(body["quick_replies"]) >= 1

    suggested = body["suggested_messes"]
    assert len(suggested) == 1
    card = suggested[0]
    assert card["id"] == world.mess_veg.id
    assert card["name"] == "Annapurna Dining Hall"
    assert card["original_price"] == 100.0
    assert card["effective_price"] == 80.0
    assert card["applied_coupon"]["code"] == "VEG20"
    assert card["is_open"] is True
    assert isinstance(card["distance_km"], (int, float))


def test_n8n_adapter_maps_postman_contract_and_bearer_auth() -> None:
    captured: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        captured.append(req)
        return httpx.Response(
            200,
            json={
                "type": "mess_results",
                "message": "Here are the best vegetarian mess options in Viman Nagar under ₹3000 per month.",
                "results": [
                    {
                        "name": "Shree Meals",
                        "area": "Viman Nagar",
                        "monthly_price": 2500,
                        "food_type": "Vegetarian",
                        "rating": 4.2,
                        "opening_time": "08:00 AM",
                        "closing_time": "10:00 PM",
                        "contact": "9000000001",
                        "address": "Near Viman Nagar Bus Stop",
                    },
                    {
                        "name": "Maharashtra Mess",
                        "area": "Viman Nagar",
                        "monthly_price": 2800,
                        "food_type": "Vegetarian",
                        "rating": 4.1,
                        "opening_time": "07:00 AM",
                        "closing_time": "09:00 PM",
                        "contact": "9000000005",
                        "address": "Near Symbiosis College",
                    },
                ],
                "is_mock_data": True,
            },
        )

    adapter = N8nWebhookChatbotAdapter(
        webhook_url="https://example.n8n.cloud/webhook-test/nearbite-chat",
        auth_token="super-secret-bearer-token",
        timeout_seconds=10.0,
        transport=httpx.MockTransport(handler),
    )

    result = adapter.send_message(
        ChatbotMessageRequest(
            message="find the best veg mess in viman nagar under 3000",
            session_id="01",
            actor=ChatbotActorContext(user_id=42, role="customer"),
            location=ChatbotLocationContext(locality="Viman Nagar", lat=18.5679, lng=73.9143),
        )
    )

    assert len(captured) == 1
    sent = captured[0]
    assert sent.method == "POST"
    assert str(sent.url) == "https://example.n8n.cloud/webhook-test/nearbite-chat"
    assert sent.headers["authorization"] == "Bearer super-secret-bearer-token"
    sent_json = json.loads(sent.content.decode("utf-8"))
    assert sent_json == {
        "message": "find the best veg mess in viman nagar under 3000",
        "sessionid": "01",
        "actor": {"user_id": 42, "role": "customer"},
        "location": {"locality": "Viman Nagar", "lat": 18.5679, "lng": 73.9143},
    }

    assert result.source == "n8n"
    assert result.session_id == "01"
    assert result.response_type == "mess_results"
    assert result.is_mock_data is True
    assert result.reply == "Here are the best vegetarian mess options in Viman Nagar under ₹3000 per month."
    assert len(result.suggested_messes) == 2

    first = result.suggested_messes[0]
    assert first.id is None  # Never fabricate DB IDs
    assert first.name == "Shree Meals"
    assert first.locality == "Viman Nagar"
    assert first.monthly_price == 2500.0
    assert first.dietary == "veg"
    assert first.rating == 4.2
    assert first.opening_time == "08:00 AM"
    assert first.closing_time == "10:00 PM"
    assert first.contact == "9000000001"
    assert first.address == "Near Viman Nagar Bus Stop"


def test_n8n_adapter_maps_live_db_response_and_omits_auth_when_unset() -> None:
    captured_headers: list[httpx.Headers] = []

    def handler(req: httpx.Request) -> httpx.Response:
        captured_headers.append(req.headers)
        return httpx.Response(
            200,
            json={
                "session_id": "sess-99",
                "reply": "Found 1 veg mess with a coupon.",
                "suggested_messes": [
                    {
                        "mess_id": 7,
                        "slug": "sai-mess",
                        "name": "Sai Mess",
                        "original_price": 100,
                        "effective_price": 80,
                        "applied_coupon": {
                            "code": "SAVE20",
                            "title": "₹20 off",
                            "discount_type": "flat",
                            "discount_value": 20,
                        },
                        "distance_km": 0.6,
                        "is_open": True,
                        "verified_item_count": 5,
                    }
                ],
                "quick_replies": ["Open messes right now", "Cheapest veg thali"],
            },
        )

    adapter = N8nWebhookChatbotAdapter(
        webhook_url="https://example.n8n.cloud/webhook/nearbite-chat",
        auth_token=None,
        transport=httpx.MockTransport(handler),
    )

    result = adapter.send_message(
        ChatbotMessageRequest(message="best value nearby", session_id="sess-99")
    )
    assert "authorization" not in captured_headers[0]
    assert result.session_id == "sess-99"
    assert result.source == "n8n"
    assert result.is_mock_data is False
    assert result.quick_replies == ["Open messes right now", "Cheapest veg thali"]
    card = result.suggested_messes[0]
    assert card.id == 7
    assert card.effective_price == 80.0
    assert card.original_price == 100.0
    assert card.applied_coupon is not None
    assert card.applied_coupon.code == "SAVE20"
    assert card.distance_km == 0.6
    assert card.is_open is True


@pytest.mark.parametrize(
    ("scenario", "expected_status"),
    [
        ("timeout", 504),
        ("http_500", 502),
        ("connect_error", 502),
        ("invalid_json", 502),
        ("list_json", 502),
        ("missing_reply", 502),
        ("bad_results_type", 502),
        ("result_missing_name", 502),
        ("non_string_reply", 502),
        ("bad_quick_replies", 502),
        ("string_is_mock_data", 502),
    ],
)
def test_n8n_adapter_maps_errors_without_leaking_secrets(
    scenario: str,
    expected_status: int,
) -> None:
    secret_url = "https://secret-host.n8n.cloud/webhook/private-path"
    secret_token = "ultra-secret-n8n-token-xyz"

    def handler(req: httpx.Request) -> httpx.Response:
        if scenario == "timeout":
            raise httpx.ReadTimeout(f"timed out hitting {secret_url}", request=req)
        if scenario == "http_500":
            return httpx.Response(500, text=f"boom {secret_token}")
        if scenario == "connect_error":
            raise httpx.ConnectError(f"cannot reach {secret_url}", request=req)
        if scenario == "invalid_json":
            return httpx.Response(200, content=b"not-json")
        if scenario == "list_json":
            return httpx.Response(200, json=[{"message": "wrapped"}])
        if scenario == "missing_reply":
            return httpx.Response(200, json={"results": []})
        if scenario == "bad_results_type":
            return httpx.Response(200, json={"message": "ok", "results": "oops"})
        if scenario == "non_string_reply":
            return httpx.Response(200, json={"message": 123, "results": []})
        if scenario == "bad_quick_replies":
            return httpx.Response(200, json={"message": "ok", "quick_replies": "not-a-list"})
        if scenario == "string_is_mock_data":
            return httpx.Response(200, json={"message": "ok", "is_mock_data": "false"})
        return httpx.Response(200, json={"message": "ok", "results": [{"area": "Deccan"}]})

    adapter = N8nWebhookChatbotAdapter(
        webhook_url=secret_url,
        auth_token=secret_token,
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(ChatbotError) as exc_info:
        adapter.send_message(ChatbotMessageRequest(message="hi", session_id="s1"))

    assert exc_info.value.status_code == expected_status
    assert secret_url not in exc_info.value.detail
    assert secret_token not in exc_info.value.detail


def test_endpoint_forwards_jwt_actor_and_ignores_spoofed_identity(
    test_settings: Settings,
    db_session: Session,
) -> None:
    world = _seed_world(db_session)
    captured_payloads: list[dict] = []

    def handler(req: httpx.Request) -> httpx.Response:
        captured_payloads.append(json.loads(req.content.decode("utf-8")))
        return httpx.Response(200, json={"message": "ok", "results": []})

    configured = test_settings.model_copy(
        update={
            "n8n_chatbot_webhook_url": "https://example.n8n.cloud/webhook/test",
            "n8n_chatbot_auth_token": "tok-123",
        }
    )
    app = create_app(configured)
    app.state.skip_init_db = True
    app.state.chatbot_port = N8nWebhookChatbotAdapter(
        webhook_url="https://example.n8n.cloud/webhook/test",
        auth_token="tok-123",
        transport=httpx.MockTransport(handler),
    )

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as tc:
        # Authenticated customer trying to spoof admin user_id=999
        res_auth = tc.post(
            "/api/chatbot/message",
            headers=_bearer(world.customer, configured),
            json={
                "message": "cheap veg thali",
                "session_id": "sess-spoof-1",
                "user_id": 999,
                "role": "admin",
            },
        )
        assert res_auth.status_code == 200
        assert captured_payloads[0]["actor"] == {
            "user_id": world.customer.id,
            "role": "customer",
        }

        # Anonymous request trying to spoof owner identity
        res_anon = tc.post(
            "/api/chatbot/message",
            json={
                "message": "cheap veg thali",
                "user_id": world.owner.id,
                "role": "owner",
            },
        )
        assert res_anon.status_code == 200
        assert res_anon.json()["session_id"]  # Server generated session_id
        assert "actor" not in captured_payloads[1]

        # Authenticated owner discovery query forwards owner JWT actor
        res_owner = tc.post(
            "/api/chatbot/message",
            headers=_bearer(world.owner, configured),
            json={"message": "find veg mess in Viman Nagar under 90"},
        )
        assert res_owner.status_code == 200
        assert captured_payloads[2]["actor"] == {
            "user_id": world.owner.id,
            "role": "owner",
        }

        # Invalid Bearer token rejected cleanly
        res_bad_token = tc.post(
            "/api/chatbot/message",
            headers={"Authorization": "Bearer not-a-real-jwt"},
            json={"message": "hello"},
        )
        assert res_bad_token.status_code == 401


def test_endpoint_propagates_upstream_timeout_without_leaking_secrets(
    test_settings: Settings,
    db_session: Session,
) -> None:
    secret_url = "https://private.n8n.cloud/webhook/secret-chat"
    secret_token = "private-token-9876"

    def handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout(f"timeout {secret_url}", request=req)

    app = create_app(test_settings)
    app.state.skip_init_db = True
    app.state.chatbot_port = N8nWebhookChatbotAdapter(
        webhook_url=secret_url,
        auth_token=secret_token,
        transport=httpx.MockTransport(handler),
    )

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as tc:
        res = tc.post("/api/chatbot/message", json={"message": "hello"})
    assert res.status_code == 504
    body_text = res.text
    assert "detail" in res.json()
    assert secret_url not in body_text
    assert secret_token not in body_text


@pytest.mark.parametrize(
    "payload",
    [
        {"message": ""},
        {"message": "   "},
        {"message": "a" * 1001},
        {"message": "hello", "session_id": "   "},
        {"message": "hello", "locality": "   "},
        {"message": "hello", "lat": 95},
        {"message": "hello", "lng": -190},
    ],
)
def test_endpoint_validation_rejects_invalid_inputs(
    client: TestClient,
    payload: dict,
) -> None:
    res = client.post("/api/chatbot/message", json=payload)
    assert res.status_code == 422


def test_owner_mutation_via_chatbot_creates_pending_proposal_without_mutating_live_db(
    client: TestClient,
    test_settings: Settings,
    db_session: Session,
) -> None:
    world = _seed_world(db_session)

    # Multi-mess owner without mess_id gets a helpful prompt, no DB change
    res_multi = client.post(
        "/api/chatbot/message",
        headers=_bearer(world.owner, test_settings),
        json={"message": "Update Deluxe Veg Thali price to 120", "session_id": "own-1"},
    )
    assert res_multi.status_code == 200
    assert "mess_id" in res_multi.json()["reply"]
    assert db_session.query(PendingChangeProposal).count() == 0

    # With mess_id, creates PendingChangeProposal and does NOT mutate Thali.original_price
    res_prop = client.post(
        "/api/chatbot/message",
        headers=_bearer(world.owner, test_settings),
        json={
            "message": "Update Deluxe Veg Thali price to 120",
            "session_id": "own-2",
            "mess_id": world.mess_veg.id,
        },
    )
    assert res_prop.status_code == 200
    body = res_prop.json()
    assert body["response_type"] == "owner_proposal"
    assert body["source"] == "local_fallback"
    assert body["proposal"] is not None
    assert body["proposal"]["status"] == ProposalStatus.PENDING.value
    assert body["proposal"]["detected_action"] == "set_thali_price"

    db_session.refresh(world.thali_veg)
    assert world.thali_veg.original_price == Decimal("100.00")


def test_owner_read_query_and_discovery_fallback(
    client: TestClient,
    test_settings: Settings,
    db_session: Session,
) -> None:
    world = _seed_world(db_session)

    res_sales = client.post(
        "/api/chatbot/message",
        headers=_bearer(world.owner, test_settings),
        json={
            "message": "What are my weekly sales?",
            "session_id": "own-q1",
            "mess_id": world.mess_veg.id,
        },
    )
    assert res_sales.status_code == 200
    assert res_sales.json()["response_type"] == "owner_query"
    assert db_session.query(PendingChangeProposal).count() == 0

    # Unrecognized owner discovery query routes to discovery instead of creating a noisy proposal
    res_disc = client.post(
        "/api/chatbot/message",
        headers=_bearer(world.owner, test_settings),
        json={
            "message": "find veg mess in Viman Nagar under 90",
            "session_id": "own-d1",
            "locality": "Viman Nagar",
        },
    )
    assert res_disc.status_code == 200
    assert res_disc.json()["response_type"] == "mess_results"
    assert len(res_disc.json()["suggested_messes"]) == 1
    assert db_session.query(PendingChangeProposal).count() == 0


def test_local_fallback_customer_activity_query_scoped_to_auth(
    client: TestClient,
    test_settings: Settings,
    db_session: Session,
) -> None:
    world = _seed_world(db_session)
    db_session.add(
        Order(
            customer_id=world.customer.id,
            mess_id=world.mess_veg.id,
            thali_id=world.thali_veg.id,
            coupon_id=world.coupon_veg.id,
            original_price=Decimal("100.00"),
            discount_amount=Decimal("20.00"),
            fee_amount=Decimal("0.00"),
            final_price=Decimal("80.00"),
            status=OrderStatus.CONFIRMED,
            payment_status=PaymentStatus.PAID,
        )
    )
    db_session.commit()

    res_anon = client.post("/api/chatbot/message", json={"message": "show my orders"})
    assert res_anon.status_code == 200
    assert "sign in" in res_anon.json()["reply"].lower()

    res_cust = client.post(
        "/api/chatbot/message",
        headers=_bearer(world.customer, test_settings),
        json={"message": "show my orders"},
    )
    assert res_cust.status_code == 200
    assert res_cust.json()["response_type"] == "customer_activity"
    assert "1 active order(s)" in res_cust.json()["reply"]


def test_n8n_mode_routes_customer_activity_in_process_without_calling_webhook(
    test_settings: Settings,
    db_session: Session,
) -> None:
    world = _seed_world(db_session)
    db_session.add(
        Order(
            customer_id=world.customer.id,
            mess_id=world.mess_veg.id,
            thali_id=world.thali_veg.id,
            coupon_id=world.coupon_veg.id,
            original_price=Decimal("100.00"),
            discount_amount=Decimal("20.00"),
            fee_amount=Decimal("0.00"),
            final_price=Decimal("80.00"),
            status=OrderStatus.CONFIRMED,
            payment_status=PaymentStatus.PAID,
        )
    )
    db_session.commit()

    webhook_calls: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        webhook_calls.append(req)
        return httpx.Response(200, json={"reply": "From n8n discovery", "suggested_messes": []})

    configured = test_settings.model_copy(
        update={
            "n8n_chatbot_webhook_url": "https://example.n8n.cloud/webhook/nearbite-chat",
            "n8n_chatbot_auth_token": "tok-activity",
        }
    )
    app = create_app(configured)
    app.state.skip_init_db = True
    app.state.chatbot_port = N8nWebhookChatbotAdapter(
        webhook_url="https://example.n8n.cloud/webhook/nearbite-chat",
        auth_token="tok-activity",
        transport=httpx.MockTransport(handler),
    )

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as tc:
        # Anonymous activity query never hits n8n and never exposes data
        res_anon = tc.post("/api/chatbot/message", json={"message": "show my orders"})
        assert res_anon.status_code == 200
        assert res_anon.json()["source"] == "local_fallback"
        assert res_anon.json()["response_type"] == "text"
        assert res_anon.json()["is_mock_data"] is False
        assert "sign in" in res_anon.json()["reply"].lower()
        assert len(webhook_calls) == 0

        # Verified Customer activity query runs in-process against live DB (no JWT forwarded to n8n)
        res_cust = tc.post(
            "/api/chatbot/message",
            headers=_bearer(world.customer, configured),
            json={"message": "show my orders", "session_id": "sess-act-1"},
        )
        assert res_cust.status_code == 200
        body = res_cust.json()
        assert body["session_id"] == "sess-act-1"
        assert body["source"] == "local_fallback"
        assert body["response_type"] == "customer_activity"
        assert body["is_mock_data"] is False
        assert "1 active order(s)" in body["reply"]
        assert "0 complaint(s)" in body["reply"]
        assert len(webhook_calls) == 0

        # Normal discovery query still delegates to n8n webhook
        res_disc = tc.post(
            "/api/chatbot/message",
            headers=_bearer(world.customer, configured),
            json={"message": "veg thali under 90", "session_id": "sess-act-2"},
        )
        assert res_disc.status_code == 200
        assert res_disc.json()["source"] == "n8n"
        assert len(webhook_calls) == 1


def test_build_chatbot_adapter_selects_by_config_and_validates_timeout() -> None:
    local = build_chatbot_adapter(Settings(app_env="test", n8n_chatbot_webhook_url=None))
    assert isinstance(local, LocalFallbackChatbotAdapter)

    remote = build_chatbot_adapter(
        Settings(
            app_env="test",
            n8n_chatbot_webhook_url="https://example.n8n.cloud/webhook-test/nearbite-chat",
            n8n_chatbot_auth_token="tok",
            n8n_chatbot_timeout_seconds=12.0,
        )
    )
    assert isinstance(remote, N8nWebhookChatbotAdapter)

    with pytest.raises(ValidationError):
        Settings(app_env="test", n8n_chatbot_timeout_seconds=0)
