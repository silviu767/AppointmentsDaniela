import uuid
from datetime import datetime, timedelta, timezone
from backend.config.config import SECRET_KEY
from backend.services.users import ALGORITHM
import pytest
from argon2 import PasswordHasher
from fastapi import HTTPException
import jwt
from backend.models.auth_tokens import AuthActionToken
from backend.models.users import User
from backend.schemas.users import UserCreate
from backend.services.auth_tokens import (
    PASSWORD_RESET,
    PASSWORD_RESET_TTL,
    hash_token,
    issue_token,
)
from backend.services.users import (
    register_user,
    reset_password,
    change_password,
)
from argon2.exceptions import VerifyMismatchError

ph = PasswordHasher()


def _create_user(db_session, email=None):
    user = User(
        email=email or f"{uuid.uuid4().hex[:8]}@test.com",
        phone="069000000",
        first_name="Test",
        last_name="User",
        password_hash=ph.hash("Parola123!"),
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def _issue_and_commit(db_session, user, purpose, now, ttl):
    raw_token = issue_token(
        db=db_session,
        user_id=user.user_id,
        email=user.email,
        purpose=purpose,
        now=now,
        ttl=ttl,
    )
    db_session.commit()
    return raw_token


def test_forgot_password_returns_generic_response(client, db_session, monkeypatch):
    def fake_send(*args, **kwargs):
        pass

    monkeypatch.setattr(
        "backend.services.users.send_password_reset_email",
        fake_send
    )

    response = client.post(
        "/api/users/password/forgot",
        json = {"email": "inexistent@example.com"},
    )

    assert response.status_code == 202
    assert response.json()["detail"] == (
    "Daca exista un cont asociat acestei adrese, vei primi instructiuni de resetare. "
    )

    user = _create_user(db_session, email = "ana@gmail.com")

    second_response = client.post(
        "/api/users/password/forgot",
        json = {"email": user.email}
    )

    assert second_response.status_code == 202
    assert second_response.json() == response.json()

    tokens = (
        db_session.query(AuthActionToken)
        .filter(AuthActionToken.user_id == user.user_id)
        .all()
    )

    assert len(tokens) == 1
    assert tokens[0].purpose == PASSWORD_RESET
    assert tokens[0].email == user.email

def test_password_reset_changes_password_and_consume_token(
        client,
        db_session, 
        monkeypatch,
):
    monkeypatch.setattr(
        "backend.services.users.send_password_change_email",
        lambda *args, **kwargs: None,
    )

    user = _create_user(db_session, email ="reset@example.com")
    now = datetime.now(timezone.utc)

    raw_token = _issue_and_commit(
        db_session = db_session,
        user = user, 
        purpose = PASSWORD_RESET,
        now = now, 
        ttl = PASSWORD_RESET_TTL,
    )

    response = client.post(
        "/api/users/password/reset",
        json={"token": raw_token, 
              "new_password": "ParolaNoua123!"},
    )

    assert response.status_code == 200

    db_session.refresh(user)

    assert user.auth_version == 1
    assert ph.verify(user.password_hash, "ParolaNoua123!")

    with pytest.raises(VerifyMismatchError):
        ph.verify(user.password_hash, "Parola123!")

    second_response = client.post(
        "/api/users/password/reset",
        json={"token": raw_token,
              "new_password": "AltaParola123!"},

    )

    assert second_response.status_code == 400

def test_login_unknown_email_returns_401(client):
    response = client.post(
        "/api/users/login",
        json={"email": "inexistent@example.com", "password": "orice"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Email sau parola incorecta"

def test_password_reset_does_not_change_email_verified(db_session, monkeypatch):
    monkeypatch.setattr(
        "backend.services.users.send_password_change_email",
        lambda *args, **kwargs: None,
    )

    for verified in (False, True):
        user = _create_user(db_session)
        user.email_verified = verified
        db_session.commit()
        now = datetime.now(timezone.utc)
        raw_token = _issue_and_commit(
            db_session=db_session,
            user=user,
            purpose=PASSWORD_RESET,
            now=now,
            ttl=PASSWORD_RESET_TTL,
        )

        reset_password(
            db=db_session,
            raw_token=raw_token,
            new_password="ParolaNoua123!",
            now=now,
        )
        db_session.refresh(user)
        assert user.email_verified is verified


def test_change_password_requires_current_password(db_session, monkeypatch):
    monkeypatch.setattr(
        "backend.services.users.send_password_change_email",
        lambda *args, **kwargs: None,
    )

    user = _create_user(db_session)

    with pytest.raises(HTTPException) as exc_info:
        change_password(
            db=db_session,
            user=user,
            current_password="Gresita123!",
            new_password="ParolaNoua123!",
        )

    assert exc_info.value.status_code == 400
    assert ph.verify(user.password_hash, "Parola123!")

    changed = change_password(
        db=db_session,
        user=user,
        current_password="Parola123!",
        new_password="ParolaNoua123!",
    )

    assert changed.auth_version == 1
    assert ph.verify(changed.password_hash, "ParolaNoua123!")


def test_change_password_endpoint_changes_password(client, owner, monkeypatch):
    monkeypatch.setattr(
        "backend.services.users.send_password_change_email",
        lambda *args, **kwargs: None,
    )
    user, headers = owner

    response = client.post(
        "/api/users/password/change",
        json={
            "current_password": "Parola123!",
            "new_password": "ParolaNoua123!",
        },
        headers=headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["detail"] == "Parola a fost schimbata cu succes!"
    assert body["access_token"]

    me_response = client.get(
        "/api/users/me",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert me_response.status_code == 200


def test_password_reset_revokes_existing_jwt(client, db_session, monkeypatch):
    monkeypatch.setattr(
        "backend.services.users.send_password_change_email",
        lambda *args, **kwargs: None,
    )

    user = _create_user(db_session, email="old-session@example.com")
    now = datetime.now(timezone.utc)

    raw_token = _issue_and_commit(
        db_session = db_session,
        user=user,
        purpose = PASSWORD_RESET,
        now = now,
        ttl = PASSWORD_RESET_TTL,
    )

    payload = {
        "sub": str(user.user_id),
        "role": user.role,
        "ver": user.auth_version,
        "exp": now + timedelta(hours=1)
    }

    token_jwt = jwt.encode(payload, SECRET_KEY, algorithm = ALGORITHM )
    headers = {"Authorization": f"Bearer {token_jwt}"}

    response = client.get("/api/users/me", headers = headers)
    assert response.status_code == 200

    reset_response = client.post("/api/users/password/reset",
                                 json={"token": raw_token, "new_password": "ParolaNoua123!"},)
    assert reset_response.status_code == 200

    
    revoked_response = client.get("/api/users/me", headers=headers)
    assert revoked_response.status_code == 401