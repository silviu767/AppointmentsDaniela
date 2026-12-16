import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from argon2 import PasswordHasher

from backend.config.config import SECRET_KEY
from backend.models.auth_tokens import AuthActionToken
from backend.models.users import User
from backend.schemas.users import UserCreate
from backend.services.auth_tokens import (
    EMAIL_CODE_MAX_ATTEMPTS,
    EMAIL_VERIFICATION_TTL,
    generate_email_code,
    hash_token,
    issue_email_code,
    verify_email_code,
)
from backend.services.users import (
    ALGORITHM,
    register_user,
    resend_verification_email,
    verify_user_email,
)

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


def _issue_code(db_session, user, now):
    code = issue_email_code(
        db=db_session,
        user_id=user.user_id,
        email=user.email,
        now=now,
    )
    db_session.commit()
    return code


def _auth_headers(user, now):
    payload = {
        "sub": str(user.user_id),
        "role": user.role,
        "ver": user.auth_version,
        "exp": now + timedelta(hours=1),
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    return {"Authorization": f"Bearer {token}"}


def test_generate_email_code_has_six_digits():
    for _ in range(20):
        code = generate_email_code()
        assert isinstance(code, str)
        assert len(code) == 6
        assert code.isdigit()


def test_issue_email_code_stores_hash_not_plain_code(db_session):
    user = _create_user(db_session)
    now = datetime.now(timezone.utc)
    code = _issue_code(db_session, user, now)

    stored = (
        db_session.query(AuthActionToken)
        .filter(AuthActionToken.user_id == user.user_id)
        .one()
    )

    assert stored.token_hash != code
    assert stored.token_hash == hash_token(code)
    assert stored.failed_attempts == 0
    assert stored.used_at is None


def test_verify_email_with_valid_code(db_session):
    user = _create_user(db_session)
    now = datetime.now(timezone.utc)
    code = _issue_code(db_session, user, now)

    verified_user = verify_user_email(
        db=db_session,
        current_user=user,
        code=code,
        now=now,
    )

    assert verified_user.email_verified is True
    stored = (
        db_session.query(AuthActionToken)
        .filter(AuthActionToken.user_id == user.user_id)
        .one()
    )
    assert stored.used_at is not None


def test_verify_email_code_rejects_wrong_code(db_session):
    user = _create_user(db_session)
    now = datetime.now(timezone.utc)
    _issue_code(db_session, user, now)

    status = verify_email_code(
        db=db_session,
        user_id=user.user_id,
        code="000000",
        now=now,
    )

    assert status == "invalid"
    db_session.refresh(user)
    assert user.email_verified is False


def test_verify_email_code_rejects_reused_code(db_session):
    user = _create_user(db_session)
    now = datetime.now(timezone.utc)
    code = _issue_code(db_session, user, now)

    assert verify_email_code(db_session, user.user_id, code, now) == "ok"
    db_session.commit()
    assert verify_email_code(db_session, user.user_id, code, now) == "invalid"


def test_verify_email_code_rejects_expired_code(db_session):
    user = _create_user(db_session)
    now = datetime.now(timezone.utc)
    code = _issue_code(db_session, user, now)

    status = verify_email_code(
        db=db_session,
        user_id=user.user_id,
        code=code,
        now=now + EMAIL_VERIFICATION_TTL + timedelta(seconds=1),
    )

    assert status == "invalid"
    stored = (
        db_session.query(AuthActionToken)
        .filter(AuthActionToken.user_id == user.user_id)
        .one()
    )
    assert stored.used_at is None


def test_verify_email_code_blocks_after_max_attempts(db_session):
    user = _create_user(db_session)
    now = datetime.now(timezone.utc)
    _issue_code(db_session, user, now)

    for attempt in range(1, EMAIL_CODE_MAX_ATTEMPTS + 1):
        status = verify_email_code(
            db=db_session,
            user_id=user.user_id,
            code="000000",
            now=now,
        )
        db_session.commit()
        if attempt < EMAIL_CODE_MAX_ATTEMPTS:
            assert status == "invalid"
        else:
            assert status == "too_many"

    stored = (
        db_session.query(AuthActionToken)
        .filter(AuthActionToken.user_id == user.user_id)
        .one()
    )
    assert stored.failed_attempts == EMAIL_CODE_MAX_ATTEMPTS

    status = verify_email_code(
        db=db_session,
        user_id=user.user_id,
        code="000000",
        now=now,
    )
    assert status == "too_many"


def test_resend_verification_invalidates_old_code(db_session, monkeypatch):
    sent = []

    def fake_send(to_email, client_name, code):
        sent.append(code)

    monkeypatch.setattr(
        "backend.services.users.send_email_verification_code",
        fake_send,
    )

    user = _create_user(db_session, email="secret@test.com")
    now = datetime.now(timezone.utc)
    old_code = _issue_code(db_session, user, now)

    resend_verification_email(db_session, user)

    assert len(sent) == 1
    new_code = sent[0]
    assert verify_email_code(db_session, user.user_id, old_code, now) == "invalid"
    assert verify_email_code(db_session, user.user_id, new_code, now) == "ok"


def test_register_rolls_back_user_when_code_issue_fails(db_session, monkeypatch):
    def fail_issue_code(**kwargs):
        raise RuntimeError("code issue failed")

    monkeypatch.setattr(
        "backend.services.users.issue_email_code",
        fail_issue_code,
    )

    user_data = UserCreate(
        email="atomic-code@example.com",
        password="Parola123",
        first_name="Test",
        last_name="Atomic",
    )

    with pytest.raises(RuntimeError):
        register_user(db_session, user_data)

    user = (
        db_session.query(User)
        .filter(User.email == "atomic-code@example.com")
        .first()
    )
    assert user is None


def test_verify_email_endpoint_requires_auth(client, db_session):
    user = _create_user(db_session, email="endpoint-code@example.com")
    now = datetime.now(timezone.utc)
    code = _issue_code(db_session, user, now)

    response = client.post(
        "/api/users/email/verify",
        json={"code": code},
    )

    assert response.status_code in (401, 403)


def test_verify_email_endpoint_with_valid_code(client, db_session):
    user = _create_user(db_session, email="endpoint-valid@example.com")
    now = datetime.now(timezone.utc)
    code = _issue_code(db_session, user, now)
    headers = _auth_headers(user, now)

    response = client.post(
        "/api/users/email/verify",
        json={"code": code},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["email_verified"] is True
    db_session.refresh(user)
    assert user.email_verified is True


def test_verify_email_endpoint_rejects_invalid_format(client, db_session):
    user = _create_user(db_session, email="endpoint-format@example.com")
    now = datetime.now(timezone.utc)
    _issue_code(db_session, user, now)
    headers = _auth_headers(user, now)

    response = client.post(
        "/api/users/email/verify",
        json={"code": "12a456"},
        headers=headers,
    )

    assert response.status_code == 422


def test_verify_email_endpoint_returns_429_after_max_attempts(client, db_session):
    user = _create_user(db_session, email="endpoint-limit@example.com")
    now = datetime.now(timezone.utc)
    _issue_code(db_session, user, now)
    headers = _auth_headers(user, now)

    for attempt in range(1, EMAIL_CODE_MAX_ATTEMPTS + 1):
        response = client.post(
            "/api/users/email/verify",
            json={"code": "000000"},
            headers=headers,
        )
        if attempt < EMAIL_CODE_MAX_ATTEMPTS:
            assert response.status_code == 400
        else:
            assert response.status_code == 429

    assert response.json()["detail"] == (
        "Prea multe încercări. Solicită un cod nou."
    )