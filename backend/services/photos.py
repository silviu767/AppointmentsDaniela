from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from backend.models.photos import Photo
from backend.models.users import User
from backend.repositories import photos as photos_repository
from backend.repositories import reviews as reviews_repository
from backend.services import storage as storage_service
from fastapi.responses import RedirectResponse


def get_photos(db: Session):
    return photos_repository.get_photos_by_kind(db, "gallery")


def create_gallery_photo(db: Session, file: UploadFile):
    stored = storage_service.upload_public_photo(file)

    photo = Photo(
        kind="gallery",
        image_url=stored["url"],
        storage_key=stored["key"],
    )

    return photos_repository.create_photo(db, photo)


def delete_photo(db: Session, photo_id: int):
    photo = photos_repository.get_photo_by_id(db, photo_id)
    if photo is None:
        raise HTTPException(status_code=404,
                            detail="Poza nu a fost gasita")

    storage_service.delete_stored_photo(photo.storage_key)

    return photos_repository.delete_photo(db, photo)


def get_photo_content(db: Session, photo_id: int, current_user: User | None):
    photo = photos_repository.get_photo_by_id(db, photo_id)

    if photo is None:
        raise HTTPException(status_code=404,
                            detail="Poza nu exista")

    if photo.kind == "gallery":
        return RedirectResponse(url=photo.image_url)

    review = reviews_repository.get_review_by_id(db, photo.review_id)

    if review is None:
        raise HTTPException(status_code=404,
                            detail="Nu a gasit acest review")

    is_public = (review.status == "approved")
    is_owner = (
        current_user is not None
        and review.appointment.user_id == current_user.user_id
    )
    is_admin = (
        current_user is not None
        and current_user.role == "admin"
    )

    if not (is_public or is_owner or is_admin):
        if current_user is None:
            raise HTTPException(status_code=401,
                                detail="Trebuie sa fii autentificat")
        raise HTTPException(status_code=403, detail="Acces interzis")

    return storage_service.build_private_photo_response(photo.storage_key)