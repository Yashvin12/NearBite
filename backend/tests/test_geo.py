from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.models import Mess, Region, User, UserRole
from app.domain.geo import GeoRepository, haversine_distance_km


def test_haversine_distance_deccan_to_shivajinagar_and_mumbai() -> None:
    # Deccan Gymkhana (18.5167, 73.8415) -> Shivajinagar JM Rd (~1.3 km)
    near_km = haversine_distance_km(18.5167, 73.8415, 18.5266, 73.8476)
    assert 1.1 <= near_km <= 1.5

    # Deccan Gymkhana -> Mumbai CST (~119 km straight-line)
    far_km = haversine_distance_km(18.5167, 73.8415, 18.9398, 72.8355)
    assert 112.0 <= far_km <= 125.0


def test_geo_repository_filters_and_sorts_by_radius(db_session: Session) -> None:
    region = Region(name="Pune Geo", center_lat=18.5167, center_lng=73.8415, radius_km=20.0)
    owner = User(
        full_name="Geo Owner",
        email="geo-owner@test.dev",
        phone="+919999990001",
        password_hash=hash_password("Pass1234!"),
        role=UserRole.OWNER,
        is_verified=True,
    )
    db_session.add_all([region, owner])
    db_session.commit()

    def make_mess(slug: str, name: str, lat: float, lng: float) -> Mess:
        return Mess(
            slug=slug,
            owner_id=owner.id,
            region_id=region.id,
            name=name,
            locality="Deccan",
            address="Pune",
            lat=lat,
            lng=lng,
            phone="+919800000000",
            timings="8 AM - 9 PM",
            closes_at="9:00 PM",
            meal_plan="Daily",
            about="Test mess",
            qr_token_secret="secret-seed",
        )

    db_session.add_all(
        [
            make_mess("closest", "Closest Mess", 18.5174, 73.8404),       # ~0.14 km
            make_mess("mid", "Shivajinagar Mess", 18.5266, 73.8476),      # ~1.27 km
            make_mess("outside", "Mumbai Far Mess", 18.9398, 72.8355),    # ~116 km
        ]
    )
    db_session.commit()

    repo = GeoRepository(db_session)
    within_1km = repo.find_messes_within_radius(
        center_lat=18.5167, center_lng=73.8415, radius_km=1.0
    )
    assert [m.mess.slug for m in within_1km] == ["closest"]

    within_3km = repo.find_messes_within_radius(
        center_lat=18.5167, center_lng=73.8415, radius_km=3.0
    )
    assert [m.mess.slug for m in within_3km] == ["closest", "mid"]
    assert within_3km[0].distance_km < within_3km[1].distance_km
