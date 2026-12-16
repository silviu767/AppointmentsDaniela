from backend.limiter import limiter
from limits.storage import MemoryStorage
from types import SimpleNamespace
from limits import parse
from backend.limiter import user_limiter, user_or_ip, limiter, Limiter
from backend.limiter import email_key
from datetime import datetime, timedelta, timezone
import jwt
import uuid
from argon2 import PasswordHasher
from backend.config.config import SECRET_KEY
from backend.models.users import User
from backend.services.users import ALGORITHM

ph = PasswordHasher()

def _activate_memory_limiter():
    original_storage = limiter._storage
    original_headers_enabled = limiter._headers_enabled
    limiter._storage = MemoryStorage()
    limiter.enabled = True
    limiter._headers_enabled = True
    limiter.reset()
    return original_storage, original_headers_enabled


def _restore_limiter(original_storage, original_headers_enabled):
    limiter.enabled = False
    limiter._storage = original_storage
    limiter._headers_enabled = original_headers_enabled

def test_register_with_limiter_enabled_returns_201(client, monkeypatch):
    monkeypatch.setattr(
        "backend.services.users.send_email_verification_code",
        lambda *args, **kwargs: None,
    )

    original_storage, original_headers_enabled = _activate_memory_limiter()

    try:
        response = client.post(
            "/api/users/register",
            json={
                "email": f"register-{uuid.uuid4().hex[:8]}@example.com",
                "password": "Parola123!",
                "first_name": "Test",
                "last_name": "User",
            },
        )

        assert response.status_code == 201
    finally:
        _restore_limiter(original_storage, original_headers_enabled)

def test_login_rate_limit_returns_429(client):
    original_storage, original_headers_enabled = _activate_memory_limiter()

    try:
        for _ in range(5):
            response = client.post(
                "/api/users/login",
                json={
                    "email": "nu-exista@example.com",
                    "password": "parola_gresita",
                },
            )
            assert response.status_code == 401

        response = client.post(
            "/api/users/login",
            json={
                "email": "nu-exista@example.com",
                "password": "parola_gresita",
            },
        )

        assert response.status_code == 429
        assert "Retry-After" in response.headers

    finally:
        _restore_limiter(original_storage, original_headers_enabled)

def test_forgot_password_rate_limit_returns_429(client):
    original_storage, original_headers_enabled = _activate_memory_limiter()

    try:
        for i in range(5):
            response = client.post(
                "/api/users/password/forgot",
                json={"email": f"user{i}@example.com"},
            )
            assert response.status_code == 202

        response = client.post(
            "/api/users/password/forgot",
            json={"email": "alt@example.com"},
        )

        assert response.status_code == 429
        assert "Retry-After" in response.headers

    finally:
        _restore_limiter(original_storage, original_headers_enabled)

def test_user_or_ip_uses_user_id():
    request = SimpleNamespace(
        state = SimpleNamespace(user=SimpleNamespace(user_id =1)),
        client = SimpleNamespace(host="1.2.3.4"),
    )
    assert user_or_ip(request) == "user:1"

def test_user_rate_limit_is_per_user():
    test_limiter = Limiter(
        key_func=user_or_ip,
        storage_uri="memory://",
        headers_enabled=False,
    )
    test_limiter.enabled = True
    test_limiter.reset()

    try:
        limit = parse("5/hour")

        for _ in range(5):
            assert test_limiter.limiter.hit(limit, "user:1") is True

        assert test_limiter.limiter.hit(limit, "user:1") is False
        assert test_limiter.limiter.hit(limit, "user:2") is True
    finally:
        test_limiter.enabled = False

def test_login_rate_limit_is_per_email():
    test_limiter = Limiter(
        key_func=user_or_ip,
        storage_uri="memory://",
        headers_enabled=False,
    )
    test_limiter.enabled = True
    test_limiter.reset()

    limit = parse("10/15 minutes")
    ana_key = email_key("Ana@Gmail.com ")
    alt_key = email_key("alt@gmail.com")

    try: 
        for _ in range(10):
            assert test_limiter.limiter.hit(limit, ana_key) is True

        assert test_limiter.limiter.hit(limit, ana_key) is False
        assert test_limiter.limiter.hit(limit, alt_key) is True
    finally:
        test_limiter.enabled = False

def test_rate_limit_response_has_cors_header(client):
    original_storage, original_headers_enabled = _activate_memory_limiter()

    try:
        for _ in range(5):
            client.post(
                "/api/users/login",
                json={"email": "cors@example.com", 
                      "password": "gresit"},
                headers = {"Origin": "http://localhost:5173"},
            )
        response = client.post(
            "/api/users/login",
            json={"email": "cors@example.com",
                  "password": "gresit"},
            headers={"Origin": "http://localhost:5173"},
        )

        assert response.status_code ==429
        assert response.headers.get("access-control-allow-origin") =="http://localhost:5173"

    finally:
        _restore_limiter(original_storage, original_headers_enabled)

def test_reset_password_rate_limit_returns_429(client):
    original_storage, original_headers_enabled = _activate_memory_limiter()

    try:
        for _ in range(10):
            response = client.post(
                "/api/users/password/reset",
                json={"token": "token-inexistent",
                      "new_password": "ParolaNoua123!"},
            )

            assert response.status_code == 400

        response = client.post(
            "/api/users/password/reset",
            json={
                "token": "token-inexistent",
                "new_password": "ParolaNoua123!",
            },
        )

        assert response.status_code == 429
        assert "Retry-After" in response.headers
    finally:
        _restore_limiter(original_storage, original_headers_enabled)

def test_verify_email_rate_limit_returns_429(client, db_session):
    original_storage, original_headers_enabled = _activate_memory_limiter()

    try:
        user = User(
            email=f"verify-limit-{uuid.uuid4().hex[:8]}@example.com",
            first_name="test",
            last_name="user",
            password_hash=ph.hash("Parola123!"),
            email_verified=False,
        )
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)

        now = datetime.now(timezone.utc)
        payload = {
            "sub": str(user.user_id),
            "role": user.role,
            "ver": user.auth_version,
            "exp": now + timedelta(hours=1),
        }
        token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
        headers = {"Authorization": f"Bearer {token}"}

        for _ in range(10):
            response = client.post(
                "/api/users/email/verify",
                json={"code": "000000"},
                headers=headers,
            )
            assert response.status_code in (400, 429)

        response = client.post(
            "/api/users/email/verify",
            json={"code": "000000"},
            headers=headers,
        )

        assert response.status_code == 429
        assert "Retry-After" in response.headers
    finally:
        _restore_limiter(original_storage, original_headers_enabled)

def test_resend_email_rate_limit_returns_429(client, db_session, monkeypatch):
    monkeypatch.setattr(
        "backend.services.users.send_email_verification_code",
        lambda *args, **kwargs: None,
    )

    original_storage, original_headers_enabled = _activate_memory_limiter()

    try:
        user = User(
            email="resend-limit@example.com",
            first_name="test",
            last_name="user",
            password_hash=ph.hash("Parola123!"),
            email_verified=False,
        )

        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)

        now = datetime.now(timezone.utc)
        payload = {
            "sub": str(user.user_id),
            "role": user.role,
            "ver": user.auth_version,
            "exp": now + timedelta(hours=1),
        }

        token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
        headers = {"Authorization": f"Bearer {token}"}

        for _ in range(5):
            response = client.post("/api/users/email/resend", headers=headers)
            assert response.status_code == 200

        response = client.post("/api/users/email/resend", headers=headers)

        assert response.status_code == 429
    finally:
        _restore_limiter(original_storage, original_headers_enabled)
