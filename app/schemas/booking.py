from datetime import date, datetime
from typing import List, Optional
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator


ALLOWED_BOOKING_STATUSES = {"pending", "confirmed", "checked_in", "completed", "cancelled"}
EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


class BookingCheckoutRequest(BaseModel):
    guest_name: str = Field(..., min_length=2, max_length=120, examples=["Алексей Смирнов"])
    guest_email: str = Field(..., max_length=255, examples=["guest@stayline.local"])
    guest_phone: str = Field(..., min_length=7, max_length=30, examples=["+7 701 555 12 34"])
    special_requests: Optional[str] = Field(default=None, max_length=1000)
    promo_code: Optional[str] = Field(default=None, max_length=40)

    @field_validator("guest_email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        val = v.strip().lower()
        if not EMAIL_REGEX.match(val):
            raise ValueError("Некорректный формат email гостя.")
        return val


class BookingStatusUpdate(BaseModel):
    status: str = Field(..., examples=["checked_in"])

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        if v not in ALLOWED_BOOKING_STATUSES:
            raise ValueError(f"Недопустимый статус. Разрешены: {', '.join(sorted(ALLOWED_BOOKING_STATUSES))}")
        return v


class BookingItemRead(BaseModel):
    id: int
    room_id: int
    room_title: Optional[str] = None
    room_number: Optional[str] = None
    check_in: date
    check_out: date
    nights: int
    guests_count: int
    price_per_night: float
    extras_price: float
    include_breakfast: bool
    include_transfer: bool
    include_late_checkout: bool
    line_total: float

    model_config = ConfigDict(from_attributes=True)


class BookingRead(BaseModel):
    id: int
    booking_code: str
    user_id: int
    guest_name: str
    guest_email: str
    guest_phone: str
    special_requests: Optional[str] = None
    promo_code_used: Optional[str] = None
    subtotal_price: float
    discount_amount: float
    total_price: float
    status: str
    created_at: datetime
    items: List[BookingItemRead] = []

    model_config = ConfigDict(from_attributes=True)
