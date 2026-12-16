from backend.models.auth_tokens import AuthActionToken
from sqlalchemy.orm import Session
from datetime import datetime

def get_active_by_token_hash(db: Session, token_hash: str, purpose: str, now: datetime):
    return (
        db.query(AuthActionToken)
        .filter(AuthActionToken.token_hash == token_hash,
                AuthActionToken.purpose == purpose,
                AuthActionToken.used_at.is_(None),
                AuthActionToken.expires_at > now,
        )
        .first()
    )
def invalidate_active_for_user(db: Session, user_id: int, purpose: str, now: datetime):
    return (
        db.query(AuthActionToken)
        .filter(AuthActionToken.user_id == user_id,
                AuthActionToken.purpose == purpose,
                AuthActionToken.used_at.is_(None),)
        .update(
            {AuthActionToken.used_at: now},
            synchronize_session=False,
        )
    )

def create_auth_action_token(db:Session, token:AuthActionToken):
    db.add(token)
    db.flush()
    return token

def delete_expired_tokens(db: Session, now: datetime):
    return (
        db.query(AuthActionToken)
        .filter(AuthActionToken.expires_at <= now)
        .delete(synchronize_session=False)
    )

def get_active_email_code_for_user(db:Session, user_id: int, purpose: str, now: datetime):
    return(
        db.query(AuthActionToken)
        .filter(AuthActionToken.user_id == user_id,
                AuthActionToken.purpose == purpose,
                AuthActionToken.used_at.is_(None),
                AuthActionToken.expires_at > now)
        .order_by(AuthActionToken.created_at.desc())
        .with_for_update()
        .first()
    )
