from backend.limiter import limiter
from limits.storage import MemoryStorage
from types import SimpleNamespace
from limits import parse
from backend.limiter import user_limiter, user_or_ip, limiter, Limiter
from backend.limiter import email_key
def _activate_memory_limiter():
     original_storage = limiter._storage
     limiter._storage = MemoryStorage()
     limiter.enabled = True
     limiter.reset()
     return original_storage

def _restore_limiter(original_storage):
    limiter.enabled = False
    limiter._storage = original_storage

def test_login_rate_limit_returns_429(client):
    original_storage = _activate_memory_limiter()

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
        _restore_limiter(original_storage)

def test_forgot_password_rate_limit_returns_429(client):
    original_storage = _activate_memory_limiter()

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
        _restore_limiter(original_storage)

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
        