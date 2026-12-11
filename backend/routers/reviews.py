from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    Request
)
from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.repositories import users as users_repository
from backend.schemas.reviews import ReviewCreate, ReviewOut
from backend.services import reviews as reviews_services
from backend.services import users as users_services
from backend.services.email import send_admin_new_review_email
from backend.limiter import user_limiter
from backend.upload_limits import LimitedMultipartRoute

router = APIRouter(prefix="/api/reviews",
                   tags=["Reviews"],
                   route_class=LimitedMultipartRoute,)


@router.get("",
            response_model=list[ReviewOut])
def get_approved_reviews(db: Session = Depends(get_db)):
    return reviews_services.get_approved_reviews(db)


@router.post("",
             response_model=ReviewOut,
             status_code=201)
@user_limiter.limit("5/hour")

def create_review(request: Request,
        background_task: BackgroundTasks,
        appointment_id: int = Form(),
        rating: int = Form(),
        comment: str | None = Form(None),
        photo: UploadFile | None = File(None),
        db: Session = Depends(get_db),
        current_user=Depends(users_services.get_verified_user)):
    try:
        review_data = ReviewCreate(
            appointment_id=appointment_id,
            rating=rating,
            comment=comment,
        )
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    review = reviews_services.create_review(
        db, review_data, current_user, photo_file=photo)

    admin = users_repository.get_admin_user(db)

    if admin and admin.email is not None:
        background_task.add_task(
            send_admin_new_review_email,
            admin.email,
            review.rating,
            review.comment,
        )

    return review

