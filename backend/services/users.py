from argon2 import PasswordHasher
from fastapi import HTTPException, Depends, Request
from sqlalchemy.orm import Session
from backend.models.users import User
from backend.repositories import users as user_repository 
from backend.schemas.users import UserCreate, UserLogin, TokenOut
from datetime import datetime, timedelta, timezone
import jwt
from argon2.exceptions import VerifyMismatchError
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from backend.database import get_db
from backend.config.config import SECRET_KEY
from backend.services.auth_tokens import EMAIL_VERIFICATION, EMAIL_VERIFICATION_TTL, InvalidActionToken, consume_token,  issue_token, invalidate_active_for_user
from backend.services.email  import build_email_verification_url, send_email_verification_email, build_password_reset_url, send_password_reset_email, send_password_change_email
ph = PasswordHasher()
from backend.services.auth_tokens import PASSWORD_RESET, PASSWORD_RESET_TTL
DUMMY_PASSWORD_HASH = ph.hash("dummy=password-for-timing")
ALGORITHM = "HS256"
security = HTTPBearer()
optional_security = HTTPBearer(auto_error=False)

def register_user(db: Session, user_data: UserCreate):
    existing_user = user_repository.get_user_by_email(db, user_data.email)
    if existing_user is not None:
        raise HTTPException(status_code=400,
                            detail="Acest email este deja folosit")
    
    hashed_password = ph.hash(user_data.password)
    new_user = User(email = user_data.email,
                     phone = user_data.phone,
                     first_name = user_data.first_name,
                     last_name = user_data.last_name,
                     password_hash = hashed_password)
    
    try:
        user_repository.create_user(db, new_user)

        raw_token = issue_token(
            db=db,
            user_id=new_user.user_id,
            email = new_user.email,
            purpose=EMAIL_VERIFICATION,
            now=datetime.now(timezone.utc),
            ttl=EMAIL_VERIFICATION_TTL
        )

        db.commit()

    except Exception:
        db.rollback()
        raise
    verification_url = build_email_verification_url(raw_token)
    send_email_verification_email(
        to_email=new_user.email,
        client_name=new_user.first_name,
        verification_url=verification_url,
    )
    return new_user

def login_user(db: Session, login_data: UserLogin):
    user = user_repository.get_user_by_email(db, login_data.email)

    if user is None or user.password_hash is None:
        try:
            ph.verify(DUMMY_PASSWORD_HASH, login_data.password)
        except VerifyMismatchError:
            pass

        raise HTTPException(status_code=401,
                            detail="Email sau parola incorecta")
    try:
        ph.verify(user.password_hash, login_data.password)

    except VerifyMismatchError:
        raise HTTPException(
            status_code=401,
            detail="Email sau parola incorecta"
        )
    
    payload = {
        "sub": str(user.user_id),
        "ver": user.auth_version,
        "role": user.role,
        "exp": datetime.now(timezone.utc) + timedelta(hours=24)
    }

    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

    return TokenOut(access_token=token)

def create_access_token(user: User) -> str:
    payload = {
        "sub": str(user.user_id),
        "ver": user.auth_version,
        "role": user.role,
        "exp": datetime.now(timezone.utc) + timedelta(hours=24),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

def get_current_user(
        request: Request,
        credentials: HTTPAuthorizationCredentials = Depends(security),
        db: Session = Depends(get_db)
):
    token = credentials.credentials

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload.get("sub"))
        token_version = payload.get("ver")

    except (jwt.PyJWTError, TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Token invalid sau expirat")

    user = user_repository.get_user_by_id(db, user_id)

    if user is None:
        raise HTTPException(status_code=401, detail="Utilizatorul nu a fost gasit")
    if token_version is None:
        raise HTTPException(status_code=401, detail="Token invalid sau expirat")

    if token_version != user.auth_version:
        raise HTTPException(status_code=401, 
                            detail="Sesiune invalida. Autentifica-te din nou.")
    request.state.user = user
    return user

def get_current_admin(current_user: User = Depends(get_current_user)):
    if current_user.role != "admin":
        raise HTTPException(status_code=403,
                            detail="Acces interzis!")
    return current_user


def get_optional_current_user(
        credentials: HTTPAuthorizationCredentials | None = Depends(optional_security),
        db: Session = Depends(get_db)) -> User | None:
    if credentials is None:
        return None

    token = credentials.credentials

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload.get("sub"))
        token_version = payload.get("ver")

    except (jwt.PyJWTError, TypeError, ValueError):
        raise HTTPException(status_code=401,
                            detail="Token invalid sau expirat")

    user = user_repository.get_user_by_id(db, user_id)

    if user is None:
        raise HTTPException(status_code=401,
                            detail="Utilizatorul nu a fost gasit")
    if token_version is None:
        raise HTTPException(status_code=401, detail="Token invalid sau expirat")

    if token_version != user.auth_version:
        raise HTTPException(
        status_code=401,
        detail="Sesiune invalida. Autentifica-te din nou.",
    )
    return user

def verify_user_email(db: Session, raw_token: str, now: datetime):
    try:
        token_data = consume_token(
            db=db,
            raw_token=raw_token,
            purpose=EMAIL_VERIFICATION,
            now=now,
        )

    except InvalidActionToken:
        raise HTTPException(
            status_code=400,
            detail="Link invalid sau expirat",
        )

    user = user_repository.get_user_by_id(db, token_data["user_id"])

    if user is None:
        raise HTTPException(
            status_code=400,
            detail="Link invalid sau expirat",
        )

    if user.email != token_data["email"]:
        raise HTTPException(
            status_code=400,
            detail="Link invalid sau expirat",
        )

    user.email_verified = True
    db.commit()

    return user

def resend_verification_email(db:Session, current_user: User):
    if current_user.email_verified is True:
        return current_user

    now = datetime.now(timezone.utc)

    try:
        raw_token = issue_token(
            db = db,
            user_id = current_user.user_id,
            email = current_user.email,
            purpose=EMAIL_VERIFICATION,
            now = now ,
            ttl = EMAIL_VERIFICATION_TTL,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    verification_url = build_email_verification_url(raw_token)
    send_email_verification_email(
            to_email=current_user.email,
            client_name=current_user.first_name,
            verification_url=verification_url,
        )
    return current_user

def get_verified_user(
        current_user: User = Depends(get_current_user),
) -> User:
    if not current_user.email_verified:
        raise HTTPException(status_code=403,
                            detail="Verifica adresa de email pentru a continua")

    return current_user

    
def request_password_reset(db: Session, email: str, now: datetime):
    user = user_repository.get_user_by_email(db, email)
    if user is None:
        return 
    try:
        raw_token = issue_token(
            db = db,
            user_id = user.user_id,
            email = user.email,
            purpose = PASSWORD_RESET,
            now = now,
            ttl = PASSWORD_RESET_TTL
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    reset_url = build_password_reset_url(raw_token)
    send_password_reset_email(
    to_email=user.email,
    client_name=user.first_name,
    reset_url=reset_url,
            )

def reset_password(db: Session, raw_token: str, new_password: str, now: datetime):
    try:
        token_data = consume_token(
            db=db,
            raw_token=raw_token,
            purpose=PASSWORD_RESET,
            now =now,
        )
    except InvalidActionToken:
        raise HTTPException(status_code=400, 
                            detail="Linkul invalid sau expirat")
    
    user = user_repository.get_user_by_id(db, token_data["user_id"])

    if user is None or user.email != token_data["email"]:
        raise HTTPException(status_code=400,
                            detail="Link invalid sau expirat")

    user.password_hash = ph.hash(new_password)
    user.auth_version += 1

    invalidate_active_for_user(db, user.user_id, PASSWORD_RESET, now)

    db.commit()

    send_password_change_email(
        to_email=user.email,
        client_name=user.first_name
    )

    return user


def change_password(db: Session, user: User, current_password: str, new_password: str) -> User:
    if user.password_hash is None:
        raise HTTPException(
            status_code=400,
            detail="Contul nu are o parolă setată",
        )

    try:
        ph.verify(user.password_hash, current_password)
    except VerifyMismatchError:
        raise HTTPException(
            status_code=400,
            detail="Parola curentă este incorectă",
        )

    user.password_hash = ph.hash(new_password)
    user.auth_version += 1
    db.commit()
    db.refresh(user)

    send_password_change_email(
        to_email=user.email,
        client_name=user.first_name,
    )

    return user
    return user