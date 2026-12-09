import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from backend.main import app
from backend.database import get_db, engine
from backend.limiter import limiter, user_limiter
import jwt
from argon2 import PasswordHasher
from fastapi import Response
from datetime import timedelta, timezone, datetime
from backend.config.config import SECRET_KEY
from backend.models.users import User
from backend.models.appointments import Appointment
from backend.models.services import Service
from backend.services import storage as storage_service
from backend.services.slots import BUSINESS_TZ
from backend.services.users import ALGORITHM
import uuid
from decimal import Decimal

limiter.enabled = False
user_limiter = False
ph = PasswordHasher()

@pytest.fixture()
def db_session():
    connection = engine.connect()
    tranzaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    yield session
    session.close()
    tranzaction.rollback()
    connection.close()

@pytest.fixture()
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()

@pytest.fixture(autouse=True)
def fake_storage(monkeypatch):
    monkeypatch.setattr(storage_service, "upload_private_photo", lambda f: "private-key")
    monkeypatch.setattr(storage_service, "upload_public_photo",
                        lambda f: {"url": "http://x/y.jpg", "key": "public-key"})
    monkeypatch.setattr(storage_service, "delete_stored_photo", lambda key: None)
    monkeypatch.setattr(storage_service, "build_private_photo_response",
                        lambda key: Response(b"img", media_type="image/jpeg"))


def _make_user(db_session, role="client"):
    user = User(email=f"{uuid.uuid4().hex[:8]}@test.com",
                phone="069000000", first_name="T", last_name="T",
                password_hash=ph.hash("Parola123!"), role=role, email_verified = True,)
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def _auth(user):
    payload = {"sub": str(user.user_id), "role": user.role, "ver": user.auth_version,
               "exp": datetime.now(timezone.utc) + timedelta(hours=1)}
    return {"Authorization": f"Bearer {jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)}"}


@pytest.fixture()
def admin(db_session):
    return _auth(_make_user(db_session, role="admin"))


@pytest.fixture()
def owner(db_session):
    user = _make_user(db_session)
    return user, _auth(user)


@pytest.fixture()
def other(db_session):
    return _auth(_make_user(db_session))


@pytest.fixture()
def completed_appointment(db_session, owner):
    user, _ = owner

    service = Service(
        name=f"serviciu-{uuid.uuid4().hex[:8]}",
        duration_minutes=60,
        price=Decimal("100.00"),
        is_active=True,
    )
    db_session.add(service)
    db_session.flush()

    start = datetime.now(BUSINESS_TZ) - timedelta(days=2)
    appt = Appointment(
        user_id=user.user_id,
        service_id=service.service_id,
        starts_at=start,
        ends_at=start + timedelta(hours=1),
        price_at_booking=Decimal("100.00"),
        status="completed",
    )
    db_session.add(appt)
    db_session.flush()
    db_session.refresh(appt)
    return appt