from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.schemas.photos import PhotoOut
from backend.services import photos as photos_service
from backend.services import users as users_service

router = APIRouter(prefix="/api/photos", tags=["Photos"])


@router.get("", response_model=list[PhotoOut])
def get_photos(db: Session = Depends(get_db)):
    return photos_service.get_photos(db)


@router.get("/{photo_id}/content")
def get_photo_content(
        photo_id: int,
        db: Session = Depends(get_db),
        current_user=Depends(users_service.get_optional_current_user)):
    return photos_service.get_photo_content(db, photo_id, current_user)
