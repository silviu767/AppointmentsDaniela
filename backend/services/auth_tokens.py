from datetime import timedelta, datetime
from sqlalchemy import update
import secrets
import hashlib
from sqlalchemy.orm import Session
from backend.models.auth_tokens import AuthActionToken
from backend.repositories.auth_tokens import invalidate_active_for_user, create_auth_action_token

EMAIL_VERIFICATION = "email_verification"
PASSWORD_RESET = "password_reset"

EMAIL_VERIFICATION_TTL = timedelta(hours = 24)
PASSWORD_RESET_TTL = timedelta(minutes = 30)

class InvalidActionToken(Exception):
    pass

def generate_raw_token() -> str:
    return secrets.token_urlsafe(32)

def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode()).hexdigest()

def issue_token(db: Session, user_id: int, email: str, purpose: str, now: datetime, ttl: timedelta) -> str:
   raw_token = generate_raw_token()
   token_hash = hash_token(raw_token)

   expires_at = now + ttl
   invalidate_active_for_user(db, user_id, purpose, now)
   new_token = AuthActionToken(
       user_id = user_id,
       purpose = purpose,
       token_hash = token_hash,
       email = email,
       expires_at = expires_at,
   )

   create_auth_action_token(db, new_token)

   return raw_token


def consume_token(db: Session, raw_token: str , purpose: str, now: datetime ) -> dict:

    token_hash = hash_token(raw_token)

    statement = (
        update(AuthActionToken)
        .where(
            AuthActionToken.token_hash == token_hash,
            AuthActionToken.purpose == purpose,
            AuthActionToken.used_at.is_(None),
            AuthActionToken.expires_at > now,
            )
            .values(used_at = now)
            .returning(
                AuthActionToken.token_id,
                AuthActionToken.user_id,
                AuthActionToken.email,
            )
    )
    row = db.execute(statement).first()

    if row is None:
        raise InvalidActionToken()

    return {
        "token_id": row.token_id,
        "user_id": row.user_id,
        "email": row.email,
    }