from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.db.models import DietaryPreference, Region, User, UserRole
from app.core.config import Settings


def _seed_user(db: Session, *, email: str, phone: str, role: UserRole, region_id: int | None = None) -> User:
    user = User(
        full_name=f"Test {role.value}",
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
    db.commit()
    db.refresh(user)
    return user


def _auth_header(settings: Settings, user: User) -> dict[str, str]:
    token = create_access_token(
        subject=str(user.id),
        role=user.role.value,
        secret_key=settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
        expires_minutes=settings.jwt_expire_minutes,
    )
    return {"Authorization": f"Bearer {token}"}


def test_portal_summaries_require_authentication(client: TestClient) -> None:
    assert client.get("/api/customer/summary").status_code == 401
    assert client.get("/api/owner/summary").status_code == 401
    assert client.get("/api/admin/summary").status_code == 401


def test_rbac_strictly_isolates_customer_owner_and_admin_routes(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    region = Region(name="Pune Test", center_lat=18.5167, center_lng=73.8415, radius_km=20.0)
    db_session.add(region)
    db_session.commit()
    db_session.refresh(region)

    customer = _seed_user(db_session, email="c@test.dev", phone="+911111111111", role=UserRole.CUSTOMER)
    owner = _seed_user(db_session, email="o@test.dev", phone="+912222222222", role=UserRole.OWNER)
    admin = _seed_user(
        db_session,
        email="a@test.dev",
        phone="+913333333333",
        role=UserRole.ADMIN,
        region_id=region.id,
    )

    c_hdr = _auth_header(test_settings, customer)
    o_hdr = _auth_header(test_settings, owner)
    a_hdr = _auth_header(test_settings, admin)

    # Customer allowed only on customer route
    assert client.get("/api/customer/summary", headers=c_hdr).status_code == 200
    assert client.get("/api/owner/summary", headers=c_hdr).status_code == 403
    assert client.get("/api/admin/summary", headers=c_hdr).status_code == 403

    # Owner allowed only on owner route
    assert client.get("/api/owner/summary", headers=o_hdr).status_code == 200
    assert client.get("/api/customer/summary", headers=o_hdr).status_code == 403
    assert client.get("/api/admin/summary", headers=o_hdr).status_code == 403

    # Admin allowed only on admin route
    admin_res = client.get("/api/admin/summary", headers=a_hdr)
    assert admin_res.status_code == 200
    assert admin_res.json()["region_name"] == "Pune Test"
    assert client.get("/api/customer/summary", headers=a_hdr).status_code == 403
    assert client.get("/api/owner/summary", headers=a_hdr).status_code == 403
