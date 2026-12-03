from fastapi import HTTPException, UploadFile
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.models.photos import Photo
from backend.models.reviews import Review
from backend.models.users import User
from backend.repositories import appointments as appointments_repository
from backend.repositories import reviews as reviews_repository
from backend.schemas.reviews import ReviewCreate, ReviewStatusUpdate
from backend.services import storage as storage_service


def get_approved_reviews(db: Session):
    return reviews_repository.get_approved_reviews(db)


def create_review(db: Session,
                  review_data: ReviewCreate,
                  current_user: User,
                  photo_file: UploadFile | None = None):
    appointment = appointments_repository.get_appointment_by_id(
        db, review_data.appointment_id)

    if appointment is None:
        raise HTTPException(status_code=404,
                            detail="Programarea nu a fost gasita")

    if appointment.user_id != current_user.user_id:
        raise HTTPException(
            status_code=403,
            detail="Nu poti lasa o recenzie pentru programarea altcuiva")

    if appointment.status != "completed":
        raise HTTPException(
            status_code=400,
            detail="Poti lasa o recenzie doar pentru o programare finalizata")

    existing_review = reviews_repository.get_review_by_appointment_id(
        db, review_data.appointment_id)

    if existing_review is not None:
        raise HTTPException(
            status_code=409,
            detail="Exista deja o recenzie la aceasta programare")

    storage_key = None
    if photo_file is not None and photo_file.filename:
        storage_key = storage_service.upload_private_photo(photo_file)

    new_review = Review(
        appointment_id=review_data.appointment_id,
        rating=review_data.rating,
        comment=review_data.comment,
    )

    try:
        db.add(new_review)
        db.flush()

        if storage_key is not None:
            new_photo = Photo(
                review_id=new_review.review_id,
                kind="review",
                image_url="",
                storage_key=storage_key,
            )
            db.add(new_photo)
            db.flush()
            new_photo.image_url = (
                f"/api/photos/{new_photo.photo_id}/content"
            )

        db.commit()
        db.refresh(new_review)
        return new_review

    except IntegrityError:
        db.rollback()
        if storage_key is not None:
            storage_service.delete_stored_photo(storage_key)
        raise HTTPException(
            status_code=409,
            detail="Exista deja o recenzie la aceasta programare")

    except Exception:
        db.rollback()
        if storage_key is not None:
            storage_service.delete_stored_photo(storage_key)
        raise


def get_all_reviews(db: Session):
    return reviews_repository.get_all_reviews(db)


def update_review_status(db: Session,
                         review_id: int,
                         status_data: ReviewStatusUpdate):
    review = reviews_repository.get_review_by_id(db, review_id)

    if review is None:
        raise HTTPException(status_code=404,
                            detail="Recenzia nu a fost gasita")

    review.status = status_data.status

    return reviews_repository.update_review(db, review)