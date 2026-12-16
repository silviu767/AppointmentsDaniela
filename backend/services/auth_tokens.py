from datetime import timedelta, datetime
from sqlalchemy import update
import secrets
import hashlib
import hmac
from sqlalchemy.orm import Session
from backend.models.auth_tokens import AuthActionToken
from backend.repositories.auth_tokens import invalidate_active_for_user, create_auth_action_token, get_active_email_code_for_user


EMAIL_VERIFICATION = "email_verification"
PASSWORD_RESET = "password_reset"

EMAIL_VERIFICATION_TTL = timedelta(minutes = 10)
PASSWORD_RESET_TTL = timedelta(minutes = 30)
EMAIL_CODE_MAX_ATTEMPTS = 5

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

def generate_email_code() ->str:
    return "".join(secrets.choice("0123456789") for _ in range(6))

def issue_email_code(db: Session, user_id:int, email:str, now: datetime) -> str:
    code = generate_email_code()

    expires_at = now + EMAIL_VERIFICATION_TTL

    invalidate_active_for_user(
        db=db,
        user_id=user_id,
        purpose=EMAIL_VERIFICATION,
        now = now,
    )
    token = AuthActionToken(
        user_id = user_id,
        purpose = EMAIL_VERIFICATION,
        token_hash = hash_token(code),
        email = email,
        expires_at = expires_at,

    )

    create_auth_action_token(db, token)
    return code

def verify_email_code(db:Session, user_id: int, code: str, now:datetime) -> str:
    token = get_active_email_code_for_user(
        db=db, 
        user_id=user_id, 
        purpose=EMAIL_VERIFICATION,
        now= now,
    )

    if token is None:
        return "invalid"

    if token.failed_attempts >= EMAIL_CODE_MAX_ATTEMPTS:
        return "too_many"

    code_hash = hash_token(code)

    if not hmac.compare_digest(token.token_hash, code_hash):
        token.failed_attempts += 1
        db.flush()

        if token.failed_attempts >= EMAIL_CODE_MAX_ATTEMPTS:
          return "too_many"

        return "invalid"

    token.used_at = now
    db.flush()
    return "ok" 