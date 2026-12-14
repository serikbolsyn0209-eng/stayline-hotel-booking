from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ReviewCreate(BaseModel):
    rating: int = Field(..., ge=1, le=5, examples=[5])
    cleanliness_rating: int = Field(default=5, ge=1, le=5, examples=[5])
    comfort_rating: int = Field(default=5, ge=1, le=5, examples=[5])
    service_rating: int = Field(default=5, ge=1, le=5, examples=[5])
    location_rating: int = Field(default=5, ge=1, le=5, examples=[5])
    comment: str = Field(
        ...,
        min_length=5,
        max_length=1500,
        examples=["Отличный просторный номер, безупречная чистота и удобное расположение."],
    )

    @field_validator("comment")
    @classmethod
    def validate_comment(cls, v: str) -> str:
        val = v.strip()
        if len(val) < 5:
            raise ValueError("Текст отзыва должен содержать не менее 5 символов.")
        return val


class ReviewUpdate(BaseModel):
    rating: Optional[int] = Field(default=None, ge=1, le=5)
    cleanliness_rating: Optional[int] = Field(default=None, ge=1, le=5)
    comfort_rating: Optional[int] = Field(default=None, ge=1, le=5)
    service_rating: Optional[int] = Field(default=None, ge=1, le=5)
    location_rating: Optional[int] = Field(default=None, ge=1, le=5)
    comment: Optional[str] = Field(default=None, min_length=5, max_length=1500)

    @field_validator("comment")
    @classmethod
    def validate_comment(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        val = v.strip()
        if len(val) < 5:
            raise ValueError("Текст отзыва должен содержать не менее 5 символов.")
        return val


class ReviewRead(BaseModel):
    id: int
    user_id: int
    user_name: str
    room_id: int
    rating: int
    cleanliness_rating: int
    comfort_rating: int
    service_rating: int
    location_rating: int
    comment: str
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class CriterionScoreRead(BaseModel):
    key: str
    label: str
    average: float
    percent: int
    reviews_count: int
    reviews_label: str


class RoomRatingSummaryRead(BaseModel):
    room_id: int
    average_rating: float
    reviews_count: int
    reviews_label: str
    criteria: List[CriterionScoreRead]
