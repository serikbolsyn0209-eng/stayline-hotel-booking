from datetime import date
from typing import Dict, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class PromoCreate(BaseModel):
    code: str = Field(..., min_length=3, max_length=40, examples=["WINTER20"])
    description: Optional[str] = Field(default=None, max_length=200)
    translations: Optional[Dict[str, Dict[str, str]]] = Field(default=None)
    discount_percent: float = Field(..., gt=0, le=80, examples=[15.0])
    min_order_amount: float = Field(default=0.0, ge=0)
    valid_until: date = Field(..., examples=["2027-12-31"])
    max_uses: int = Field(default=100, ge=1, le=100000)
    is_active: bool = Field(default=True)

    @field_validator("code")
    @classmethod
    def normalize_code(cls, v: str) -> str:
        return v.strip().upper()


class PromoUpdate(BaseModel):
    code: Optional[str] = Field(default=None, min_length=3, max_length=40)
    description: Optional[str] = Field(default=None, max_length=200)
    translations: Optional[Dict[str, Dict[str, str]]] = None
    discount_percent: Optional[float] = Field(default=None, gt=0, le=80)
    min_order_amount: Optional[float] = Field(default=None, ge=0)
    valid_until: Optional[date] = None
    max_uses: Optional[int] = Field(default=None, ge=1, le=100000)
    is_active: Optional[bool] = None

    @field_validator("code")
    @classmethod
    def normalize_code(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return v.strip().upper()


class PromoRead(BaseModel):
    id: int
    code: str
    description: Optional[str] = None
    translations: Optional[Dict[str, Dict[str, str]]] = None
    discount_percent: float
    min_order_amount: float
    valid_until: date
    max_uses: int
    current_uses: int
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class PromoValidateRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=40)
    subtotal: float = Field(..., ge=0)


class PromoValidateResponse(BaseModel):
    valid: bool
    code: str
    discount_percent: float = 0.0
    discount_amount: float = 0.0
    final_total: float = 0.0
    message: str
