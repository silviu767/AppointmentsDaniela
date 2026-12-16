from  fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.schemas.users import (
    UserCreate,
    UserOut,
    UserLogin,
    TokenOut,
    EmailVerificationRequest,
    PasswordForgotRequest,
    PasswordResetRequest,
    PasswordChangeRequest,
    PasswordChangeResponse,
)
from backend.services import users as users_service
from backend.limiter import limiter, email_key
from datetime import datetime, timezone
from backend.models.users import User
from fastapi.responses import JSONResponse
from limits import parse

router = APIRouter(prefix="/api/users",
                   tags = ['Users'])

@router.post("/register",
             response_model=UserOut,
             status_code=201
             )
@limiter.limit("5/minute")

def post_users(request: Request, response: Response, user_data: UserCreate, db: Session = Depends(get_db)):
    return users_service.register_user(db, user_data)

@router.post("/login",
             response_model=TokenOut)

@limiter.limit("5/minute")

def login(request: Request, response: Response, user_data: UserLogin, db: Session = Depends(get_db)):
    if limiter.enabled:
         key = email_key(str(user_data.email))
         limit_item = parse("10/15 minutes")
         
         if not limiter.limiter.hit(limit_item, key):
            return JSONResponse(
                status_code=429,
                content={"detail": "Prea multe incercari de autentificare "},
                headers={"Retry-After": "900"},
            )
    return users_service.login_user(db, user_data)


@router.get("/me",
            response_model=UserOut)

def get_me(current_user = Depends(users_service.get_current_user)):
    return current_user

@router.post("/email/verify", response_model=UserOut)
@limiter.limit("10/hour")

def verify_email(request: Request, response: Response, payload: EmailVerificationRequest, db: Session = Depends(get_db), current_user: User = Depends(users_service.get_current_user)):
    return users_service.verify_user_email(
        db=db,
        current_user=current_user,
        code=payload.code,
        now=datetime.now(timezone.utc)
    )

@router.post("/email/resend", response_model = UserOut)
@limiter.limit("5/hour")
def resend_verification_email(
    request: Request,
    response: Response,
    db: Session =  Depends(get_db),
    current_user: User = Depends(users_service.get_current_user),
):
    return users_service.resend_verification_email(db, current_user)

@router.post("/password/forgot", status_code=202)
@limiter.limit("5/hour")
def forgot_password(
    request: Request,
    response: Response,
    payload: PasswordForgotRequest,
    db: Session = Depends(get_db)
):
    if limiter.enabled:
        key= email_key(str(payload.email))
        limit_item = parse("3/hour")

        if not limiter.limiter.hit(limit_item, key):
            return JSONResponse(
                status_code=429,
                content={"detail": "Prea multe incercari de a resetare"},
                headers={"Retry-After": "3600"},
            )
    users_service.request_password_reset(
        db=db,
        email=payload.email,
        now = datetime.now(timezone.utc)
    )
    
    return JSONResponse(
        status_code =202,
        content = {
        "detail": "Daca exista un cont asociat acestei adrese, vei primi instructiuni de resetare. "
    },
    )

@router.post("/password/reset")
@limiter.limit("10/hour")

def reset_password(
    request: Request,
    response: Response,
    payload: PasswordResetRequest,
    db: Session = Depends(get_db),
):

    users_service.reset_password(
        db=db,
        raw_token=payload.token,
        new_password=payload.new_password,
        now=datetime.now(timezone.utc),
    )

    return JSONResponse(
        status_code=200,
        content={"detail": "Parola a fost schimbata cu succes!"}
    )

@router.post("/password/change", response_model=PasswordChangeResponse)
@limiter.limit("10/hour")
def change_password(
    request: Request,
    response: Response,
    payload: PasswordChangeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(users_service.get_current_user),
):
    user = users_service.change_password(
        db=db,
        user=current_user,
        current_password=payload.current_password,
        new_password=payload.new_password,
    )

    token = users_service.create_access_token(user)
    return PasswordChangeResponse(
        detail="Parola a fost schimbata cu succes!",
        access_token=token,
    )