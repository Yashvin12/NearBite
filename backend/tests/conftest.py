from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.base import Base
from app.db.session import build_engine, get_db, init_db
from app.main import create_app


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    db_file = tmp_path / "test_nearbite.db"
    return Settings(
        app_env="test",
        database_url=f"sqlite:///{db_file.as_posix()}",
        jwt_secret_key="test-jwt-secret-key-at-least-32-characters-long",
        jwt_expire_minutes=30,
        otp_expire_minutes=10,
        otp_max_attempts=3,
        groq_api_key=None,
        whisper_provider=None,
        whisper_api_key=None,
        whisper_api_url=None,
        ocr_provider=None,
        ocr_api_key=None,
        ocr_api_url=None,
        n8n_service_api_key="test-n8n-service-key-secret-value-12345",
    )


@pytest.fixture()
def db_session(test_settings: Settings) -> Generator[Session, None, None]:
    engine = build_engine(test_settings.database_url)
    init_db(engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    session = testing_session()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(test_settings: Settings, db_session: Session) -> Generator[TestClient, None, None]:
    app = create_app(test_settings)
    app.state.skip_init_db = True

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
