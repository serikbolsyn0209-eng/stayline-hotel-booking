from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, ForeignKey, Integer, Text
from sqlalchemy.orm import relationship

from app.database import Base


class Review(Base):
    __tablename__ = "reviews"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    room_id = Column(Integer, ForeignKey("rooms.id", ondelete="CASCADE"), nullable=False, index=True)
    rating = Column(Integer, nullable=False)  # 1..5 overall
    cleanliness_rating = Column(Integer, nullable=False, default=5)  # 1..5 Чистота
    comfort_rating = Column(Integer, nullable=False, default=5)      # 1..5 Комфорт
    service_rating = Column(Integer, nullable=False, default=5)      # 1..5 Сервис и персонал
    location_rating = Column(Integer, nullable=False, default=5)     # 1..5 Расположение и вид
    comment = Column(Text, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="reviews")
    room = relationship("Room", back_populates="reviews")
