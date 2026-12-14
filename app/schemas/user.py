from datetime import datetime
from typing import Optional
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator


EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


class UserCreate(BaseModel):
    email: str = Field(..., max_length=255, examples=["guest@example.com"])
    full_name: str = Field(..., min_length=2, max_length=120, examples=["Алексей Смирнов"])
    phone: Optional[str] = Field(default=None, max_length=30, examples=["+7 701 555 12 34"])
    password: str = Field(..., min_length=6, max_length=72, examples=["SecurePass123"])

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        val = v.strip().lower()
        if not EMAIL_REGEX.match(val):
            raise ValueError("Укажите корректный адрес электронной почты (например, user@domain.kz).")
        return val

    @field_validator("full_name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        val = v.strip()
        if len(val) < 2:
            raise ValueError("Имя должно содержать не менее 2 символов.")
        return val


class UserLogin(BaseModel):
    email: str = Field(..., examples=["guest@stayline.local"])
    password: str = Field(..., min_length=1, examples=["Guest123!"])


class UserRead(BaseModel):
    id: int
    email: str
    full_name: str
    phone: Optional[str] = None
    role: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead
