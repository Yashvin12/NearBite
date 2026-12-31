from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Mess, Thali, ThaliItem, User, UserRole
from scripts.seed_dev import seed_database


def test_seed_database_populates_dataset_and_is_idempotent(db_session: Session) -> None:
    first = seed_database(db_session)
    second = seed_database(db_session)

    assert first == second
    assert first["regions"] == 1
    assert first["messes"] == 6
    assert first["users"] >= 3
    assert first["orders"] >= 3
    assert first["verified_reviews"] >= 3
    assert first["audit_logs"] >= 1

    roles = set(db_session.scalars(select(User.role)).all())
    assert {UserRole.CUSTOMER, UserRole.OWNER, UserRole.ADMIN}.issubset(roles)

    # Confirm Aai Mess thali has 6 verified constituent items in relational tables.
    aai = db_session.scalar(select(Mess).where(Mess.slug == "aai-mess"))
    assert aai is not None
    aai_thali = db_session.scalar(select(Thali).where(Thali.mess_id == aai.id, Thali.is_signature.is_(True)))
    assert aai_thali is not None
    item_count = db_session.scalar(select(func.count(ThaliItem.id)).where(ThaliItem.thali_id == aai_thali.id))
    assert item_count == 6
