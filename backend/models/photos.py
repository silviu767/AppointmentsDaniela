from sqlalchemy import Column, Integer, String, DateTime, CheckConstraint, ForeignKey
from sqlalchemy.sql import func
from backend.database import Base

class Photo(Base):
    __tablename__ = "photos"

    photo_id = Column(Integer, primary_key=True, autoincrement=True)
    review_id = Column(Integer, ForeignKey("reviews.review_id", ondelete="CASCADE"), nullable=True, unique=True)
    kind = Column(String, nullable=False)
    image_url = Column(String, nullable=False)
    storage_key = Column(String, nullable= False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint("kind IN ('gallery', 'review')", name="valid_kind"), 
        CheckConstraint("(kind = 'gallery' AND review_id IS NULL) OR (kind = 'review' AND review_id IS NOT NULL)", name="review_only_for_review_photo")
    )
