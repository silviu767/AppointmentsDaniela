import uuid
from datetime import datetime, timedelta, timezone

import pytest
from argon2 import PasswordHasher
from fastapi import HTTPException

from backend.models.auth_tokens import AuthActionToken
from backend.models.users import User
from backend.schemas.users import UserCreate
from backend.services.auth_tokens import (
    EMAIL_VERIFICATION,
    EMAIL_VERIFICATION_TTL,
    PASSWORD_RESET,
    PASSWORD_RESET_TTL,
    hash_token,
    issue_token,
)
from backend.services.users import verify_user_email, register_user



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


def test_verify_email_with_valid_token(db_session):
    user = _create_user(db_session)
    now = datetime.now(timezone.utc)

    raw_token = _issue_and_commit(
        db_session=db_session,
        user=user,
        purpose=EMAIL_VERIFICATION,
        now=now,
        ttl=EMAIL_VERIFICATION_TTL,
    )

    verified_user = verify_user_email(
        db=db_session,
        raw_token=raw_token,
        now=now,
    )

    assert verified_user.email_verified is True

    stored_token = (
        db_session.query(AuthActionToken)
        .filter(AuthActionToken.user_id == user.user_id)
        .one()
    )

    assert stored_token.used_at is not None
    assert stored_token.token_hash != raw_token
    assert stored_token.token_hash == hash_token(raw_token)


def test_verify_email_rejects_reused_token(db_session):
    user = _create_user(db_session)
    now = datetime.now(timezone.utc)

    raw_token = _issue_and_commit(
        db_session=db_session,
        user=user,
        purpose=EMAIL_VERIFICATION,
        now=now,
        ttl=EMAIL_VERIFICATION_TTL,
    )

    verify_user_email(
        db=db_session,
        raw_token=raw_token,
        now=now,
    )

    with pytest.raises(HTTPException) as exc_info:
        verify_user_email(
            db=db_session,
            raw_token=raw_token,
            now=now,
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "Link invalid sau expirat"


def test_verify_email_rejects_expired_token(db_session):
    user = _create_user(db_session)
    now = datetime.now(timezone.utc)

    raw_token = _issue_and_commit(
        db_session=db_session,
        user=user,
        purpose=EMAIL_VERIFICATION,
        now=now,
        ttl=EMAIL_VERIFICATION_TTL,
    )

    with pytest.raises(HTTPException) as exc_info:
        verify_user_email(
            db=db_session,
            raw_token=raw_token,
            now=now + EMAIL_VERIFICATION_TTL + timedelta(seconds=1),
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "Link invalid sau expirat"

    stored_token = (
        db_session.query(AuthActionToken)
        .filter(AuthActionToken.user_id == user.user_id)
        .one()
    )
    assert stored_token.used_at is None


def test_verify_email_rejects_password_reset_token(db_session):
    user = _create_user(db_session)
    now = datetime.now(timezone.utc)

    raw_token = _issue_and_commit(
        db_session=db_session,
        user=user,
        purpose=PASSWORD_RESET,
        now=now,
        ttl=PASSWORD_RESET_TTL,
    )

    with pytest.raises(HTTPException) as exc_info:
        verify_user_email(
            db=db_session,
            raw_token=raw_token,
            now=now,
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "Link invalid sau expirat"


def test_verify_email_rejects_token_for_different_email(db_session):
    user = _create_user(db_session, email="old@example.com")
    now = datetime.now(timezone.utc)

    raw_token = _issue_and_commit(
        db_session=db_session,
        user=user,
        purpose=EMAIL_VERIFICATION,
        now=now,
        ttl=EMAIL_VERIFICATION_TTL,
    )

    user.email = "new@example.com"
    db_session.commit()

    with pytest.raises(HTTPException) as exc_info:
        verify_user_email(
            db=db_session,
            raw_token=raw_token,
            now=now,
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "Link invalid sau expirat"
    assert user.email_verified is False

def test_register_roll_back_user_when_token_issue_fails(db_session, monkeypatch):
    email="atomic@example.com"

    def fail_issue_token(**kwargs):
        raise RuntimeError("token issue failed")

    monkeypatch.setattr(
        "backend.services.users.issue_token",
        fail_issue_token,
    )

    user_data = UserCreate(
        email = "atomic@example.com",
        password = "Parola123",
        first_name = "Test",
        last_name = "Atomic",

    )

    with pytest.raises(RuntimeError):
        register_user(db_session, user_data)

    user = (
        db_session.query(User)
        .filter(User.email == "atomic@example.com")
        .first()
    )

    assert user is None