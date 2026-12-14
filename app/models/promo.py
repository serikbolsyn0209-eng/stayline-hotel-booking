from datetime import date
from sqlalchemy import Boolean, Column, Date, Float, Integer, JSON, String

from app.database import Base


class PromoCode(Base):
    __tablename__ = "promo_codes"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(40), unique=True, index=True, nullable=False)
    description = Column(String(200), nullable=True)
    translations = Column(JSON, nullable=True, default=dict)
    discount_percent = Column(Float, nullable=False)
    min_order_amount = Column(Float, default=0.0, nullable=False)
    valid_until = Column(Date, nullable=False)
    max_uses = Column(Integer, default=100, nullable=False)
    current_uses = Column(Integer, default=0, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
