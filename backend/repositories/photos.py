from sqlalchemy.orm import Session
from backend.models.photos import Photo


def get_all_photos(db: Session):
    return db.query(Photo).order_by(Photo.created_at.desc()).all()


def get_photos_by_kind(db: Session, kind: str):
    return db.query(Photo).filter(Photo.kind == kind).order_by(Photo.created_at.desc()).all()


def get_photo_by_id(db: Session, photo_id: int):
    return db.query(Photo).filter(Photo.photo_id == photo_id).first()


def get_review_photo(db: Session, review_id: int):
    return (
        db.query(Photo)
        .filter(Photo.review_id == review_id)
        .filter(Photo.kind == "review")
        .first()
    )


def create_photo(db: Session, photo: Photo):
    db.add(photo)
    db.commit()
    db.refresh(photo)
    return photo


def delete_photo(db: Session, photo: Photo):
    db.delete(photo)
    db.commit()
