from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import utcnow
from app.db.models import OtpVerification


def _request_otp(client: TestClient, identifier: str, purpose: str = "register") -> str:
    res = client.post(
        "/api/auth/otp/request",
        json={"identifier": identifier, "purpose": purpose},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["purpose"] == purpose
    assert "debug_otp" in body
    assert len(body["debug_otp"]) == 6
    return body["debug_otp"]


def test_otp_request_and_verify_succeeds(client: TestClient) -> None:
    code = _request_otp(client, "diner@example.com", purpose="register")
    verify_res = client.post(
        "/api/auth/otp/verify",
        json={"identifier": "diner@example.com", "purpose": "register", "code": code},
    )
    assert verify_res.status_code == 200
    assert verify_res.json()["verified"] is True


def test_otp_wrong_code_increments_attempts_and_locks_out(client: TestClient) -> None:
    code = _request_otp(client, "lock@example.com", purpose="register")
    for _ in range(3):
        bad = client.post(
            "/api/auth/otp/verify",
            json={"identifier": "lock@example.com", "purpose": "register", "code": "000000"},
        )
        assert bad.status_code == 400

    # Even the valid code is rejected once max attempts (3 in test settings) is reached.
    locked = client.post(
        "/api/auth/otp/verify",
        json={"identifier": "lock@example.com", "purpose": "register", "code": code},
    )
    assert locked.status_code == 429


def test_otp_expired_is_rejected(client: TestClient, db_session: Session) -> None:
    code = _request_otp(client, "expired@example.com", purpose="register")
    otp_row = db_session.scalar(
        select(OtpVerification).where(OtpVerification.identifier == "expired@example.com")
    )
    assert otp_row is not None
    otp_row.expires_at = utcnow() - timedelta(minutes=1)
    db_session.commit()

    res = client.post(
        "/api/auth/otp/verify",
        json={"identifier": "expired@example.com", "purpose": "register", "code": code},
    )
    assert res.status_code == 400
    assert "expired" in res.json()["detail"].lower()


def test_register_requires_verified_otp_and_returns_jwt(client: TestClient) -> None:
    # Attempting registration before OTP verification fails.
    unverified = client.post(
        "/api/auth/register",
        json={
            "full_name": "Rohan Patil",
            "email": "rohan@example.com",
            "phone": "+919823000001",
            "password": "StrongPassword123",
            "role": "customer",
            "dietary_preference": "veg",
        },
    )
    assert unverified.status_code == 400

    code = _request_otp(client, "rohan@example.com", purpose="register")
    assert (
        client.post(
            "/api/auth/otp/verify",
            json={"identifier": "rohan@example.com", "purpose": "register", "code": code},
        ).status_code
        == 200
    )

    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Rohan Patil",
            "email": "rohan@example.com",
            "phone": "+919823000001",
            "password": "StrongPassword123",
            "role": "customer",
            "dietary_preference": "veg",
        },
    )
    assert reg.status_code == 201
    data = reg.json()
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "rohan@example.com"
    assert data["user"]["role"] == "customer"
    assert data["user"]["is_verified"] is True
    assert "password_hash" not in data["user"]

    me = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {data['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["full_name"] == "Rohan Patil"


def test_self_registration_as_admin_is_forbidden(client: TestClient) -> None:
    code = _request_otp(client, "hacker@example.com", purpose="register")
    client.post(
        "/api/auth/otp/verify",
        json={"identifier": "hacker@example.com", "purpose": "register", "code": code},
    )
    res = client.post(
        "/api/auth/register",
        json={
            "full_name": "Not An Admin",
            "email": "hacker@example.com",
            "phone": "+919823000099",
            "password": "StrongPassword123",
            "role": "admin",
        },
    )
    assert res.status_code == 403


def test_login_and_duplicate_registration_behavior(client: TestClient) -> None:
    code = _request_otp(client, "meera@example.com", purpose="register")
    client.post(
        "/api/auth/otp/verify",
        json={"identifier": "meera@example.com", "purpose": "register", "code": code},
    )
    first = client.post(
        "/api/auth/register",
        json={
            "full_name": "Meera Joshi",
            "email": "meera@example.com",
            "phone": "+919823000002",
            "password": "SecretPassword456",
            "role": "owner",
        },
    )
    assert first.status_code == 201

    wrong_pw = client.post(
        "/api/auth/login",
        json={"identifier": "meera@example.com", "password": "WrongPassword"},
    )
    assert wrong_pw.status_code == 401

    login_by_phone = client.post(
        "/api/auth/login",
        json={"identifier": "+919823000002", "password": "SecretPassword456"},
    )
    assert login_by_phone.status_code == 200
    assert login_by_phone.json()["user"]["role"] == "owner"

    # Second registration using already-consumed OTP fails.
    duplicate = client.post(
        "/api/auth/register",
        json={
            "full_name": "Meera Again",
            "email": "meera@example.com",
            "phone": "+919823000003",
            "password": "SecretPassword456",
            "role": "owner",
        },
    )
    assert duplicate.status_code in {400, 409}


def test_me_endpoint_rejects_missing_and_invalid_tokens(client: TestClient) -> None:
    assert client.get("/api/auth/me").status_code == 401
    assert (
        client.get("/api/auth/me", headers={"Authorization": "Bearer invalid.token.here"}).status_code
        == 401
    )
