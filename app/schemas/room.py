from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.category import CategoryRead


class RoomBase(BaseModel):
    title: str = Field(..., min_length=3, max_length=160, examples=["Панорамный Люкс Executive"])
    room_number: str = Field(..., min_length=1, max_length=20, examples=["501"])
    category_id: int = Field(..., gt=0, examples=[1])
    description: str = Field(..., min_length=10, max_length=3000)
    price_per_night: float = Field(..., gt=0, le=5000000, examples=[45000.0])
    capacity: int = Field(..., ge=1, le=12, examples=[2])
    area_sqm: float = Field(..., gt=5, le=1000, examples=[42.5])
    floor: int = Field(..., ge=1, le=100, examples=[5])
    bed_type: str = Field(..., min_length=2, max_length=100, examples=["1 кровать King-size"])
    view_type: str = Field(..., min_length=2, max_length=100, examples=["Панорамный вид на парк"])
    amenities: str = Field(default="Wi-Fi,Кондиционер", max_length=500)
    image_url: str = Field(default="/static/uploads/room_01.jpg", max_length=500)
    gallery_urls: Optional[str] = Field(default=None, max_length=4000)
    translations: Optional[Dict[str, Dict[str, str]]] = Field(default=None)
    is_available: bool = Field(default=True)

    @field_validator("price_per_night")
    @classmethod
    def validate_price(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Стоимость за ночь должна быть строго больше 0.")
        return round(v, 2)


class RoomCreate(RoomBase):
    pass


class RoomUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=160)
    room_number: Optional[str] = Field(default=None, min_length=1, max_length=20)
    category_id: Optional[int] = Field(default=None, gt=0)
    description: Optional[str] = Field(default=None, min_length=10, max_length=3000)
    price_per_night: Optional[float] = Field(default=None, gt=0, le=5000000)
    capacity: Optional[int] = Field(default=None, ge=1, le=12)
    area_sqm: Optional[float] = Field(default=None, gt=5, le=1000)
    floor: Optional[int] = Field(default=None, ge=1, le=100)
    bed_type: Optional[str] = Field(default=None, min_length=2, max_length=100)
    view_type: Optional[str] = Field(default=None, min_length=2, max_length=100)
    amenities: Optional[str] = Field(default=None, max_length=500)
    image_url: Optional[str] = Field(default=None, max_length=500)
    gallery_urls: Optional[str] = Field(default=None, max_length=4000)
    translations: Optional[Dict[str, Dict[str, str]]] = None
    is_available: Optional[bool] = None


class GalleryImageAction(BaseModel):
    image_url: str = Field(..., min_length=1, max_length=500)


class RoomRead(BaseModel):
    id: int
    title: str
    room_number: str
    category_id: int
    category: Optional[CategoryRead] = None
    description: str
    price_per_night: float
    capacity: int
    area_sqm: float
    floor: int
    bed_type: str
    view_type: str
    amenities: str
    image_url: str
    gallery_urls: Optional[str] = None
    all_images: List[str] = []
    translations: Optional[Dict[str, Dict[str, str]]] = None
    is_available: bool
    average_rating: float
    reviews_count: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PaginatedRoomsResponse(BaseModel):
    items: List[RoomRead]
    total: int
    page: int
    per_page: int
    pages: int
