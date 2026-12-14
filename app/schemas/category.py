from typing import Dict, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator
import re


class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100, examples=["Бизнес"])
    slug: str = Field(..., min_length=2, max_length=100, examples=["business"])
    description: Optional[str] = Field(default=None, max_length=500)
    translations: Optional[Dict[str, Dict[str, str]]] = Field(default=None)

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, v: str) -> str:
        val = v.strip().lower()
        if not re.match(r"^[a-z0-9-]+$", val):
            raise ValueError("Slug может содержать только строчные латинские буквы, цифры и дефис.")
        return val


class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    slug: Optional[str] = Field(default=None, min_length=2, max_length=100)
    description: Optional[str] = Field(default=None, max_length=500)
    translations: Optional[Dict[str, Dict[str, str]]] = None


class CategoryRead(BaseModel):
    id: int
    name: str
    slug: str
    description: Optional[str] = None
    translations: Optional[Dict[str, Dict[str, str]]] = None

    model_config = ConfigDict(from_attributes=True)
