from datetime import date
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CartItemCreate(BaseModel):
    room_id: int = Field(..., gt=0, examples=[1])
    check_in: date = Field(..., examples=["2026-12-15"])
    check_out: date = Field(..., examples=["2026-12-18"])
    guests_count: int = Field(..., ge=1, le=12, examples=[2])
    include_breakfast: bool = Field(default=False)
    include_transfer: bool = Field(default=False)
    include_late_checkout: bool = Field(default=False)

    @model_validator(mode="after")
    def validate_dates(self):
        if self.check_in < date.today():
            raise ValueError("Дата заезда не может быть в прошлом.")
        if self.check_out <= self.check_in:
            raise ValueError("Дата выезда должна быть строго позже даты заезда (минимум 1 ночь).")
        if (self.check_out - self.check_in).days > 60:
            raise ValueError("Максимальная длительность одного бронирования — 60 ночей.")
        return self


class CartItemUpdate(BaseModel):
    check_in: Optional[date] = None
    check_out: Optional[date] = None
    guests_count: Optional[int] = Field(default=None, ge=1, le=12)
    include_breakfast: Optional[bool] = None
    include_transfer: Optional[bool] = None
    include_late_checkout: Optional[bool] = None


class CartItemRead(BaseModel):
    id: int
    room_id: int
    room_title: str
    room_number: str
    room_image: str
    price_per_night: float
    check_in: date
    check_out: date
    nights: int
    guests_count: int
    include_breakfast: bool
    include_transfer: bool
    include_late_checkout: bool
    extras_price: float
    line_total: float

    model_config = ConfigDict(from_attributes=True)


class CartSummaryRead(BaseModel):
    items: List[CartItemRead]
    items_count: int
    subtotal: float
