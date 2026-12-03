from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PhotoCreate(BaseModel):
    kind: Literal["gallery", "review"]
    image_url: str = Field(min_length=1)
    review_id: int | None = None


class PhotoOut(BaseModel):
    photo_id: int
    review_id: int | None = None
    kind: str
    image_url: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

