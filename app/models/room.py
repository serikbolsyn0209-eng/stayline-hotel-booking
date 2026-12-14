from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class Room(Base):
    __tablename__ = "rooms"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(160), nullable=False, index=True)
    room_number = Column(String(20), unique=True, nullable=False)
    category_id = Column(Integer, ForeignKey("categories.id", ondelete="CASCADE"), nullable=False, index=True)
    description = Column(Text, nullable=False)
    price_per_night = Column(Float, nullable=False, index=True)
    capacity = Column(Integer, nullable=False, default=2)
    area_sqm = Column(Float, nullable=False, default=24.0)
    floor = Column(Integer, nullable=False, default=2)
    bed_type = Column(String(100), nullable=False, default="1 двуспальная кровать (King)")
    view_type = Column(String(100), nullable=False, default="Вид на город")
    amenities = Column(Text, nullable=False, default="Wi-Fi,Кондиционер")
    image_url = Column(String(500), nullable=False, default="/static/uploads/room_01.jpg")
    gallery_urls = Column(Text, nullable=True)
    translations = Column(JSON, nullable=True, default=dict)
    is_available = Column(Boolean, default=True, nullable=False)
    average_rating = Column(Float, default=0.0, nullable=False)
    reviews_count = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    category = relationship("Category", back_populates="rooms")
    cart_items = relationship("CartItem", back_populates="room", cascade="all, delete-orphan")
    booking_items = relationship("BookingItem", back_populates="room", cascade="all, delete-orphan")
    reviews = relationship("Review", back_populates="room", cascade="all, delete-orphan")
    favorites = relationship("Favorite", back_populates="room", cascade="all, delete-orphan")

    @property
    def amenities_list(self) -> list[str]:
        if not self.amenities:
            return []
        return [a.strip() for a in self.amenities.split(",") if a.strip()]

    @property
    def gallery_list(self) -> list[str]:
        if not self.gallery_urls:
            return []
        return [u.strip() for u in self.gallery_urls.split(",") if u.strip()]

    @property
    def all_images(self) -> list[str]:
        images: list[str] = []
        if self.image_url and self.image_url.strip():
            images.append(self.image_url.strip())
        for u in self.gallery_list:
            if u not in images:
                images.append(u)
        return images
