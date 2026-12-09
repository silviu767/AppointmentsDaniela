from backend.limiter import limiter
from limits.storage import MemoryStorage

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
        for _ in range(5):
            response = client.post(
                "/api/users/password/forgot",
                json={"email": "nu-exista@example.com"},
            )
            assert response.status_code == 202

        response = client.post(
            "/api/users/password/forgot",
            json={"email": "nu-exista@example.com"},
        )

        assert response.status_code == 429
        assert "Retry-After" in response.headers

    finally:
        _restore_limiter(original_storage)