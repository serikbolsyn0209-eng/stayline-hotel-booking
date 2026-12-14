from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class Booking(Base):
    __tablename__ = "bookings"

    id = Column(Integer, primary_key=True, index=True)
    booking_code = Column(String(24), unique=True, index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    guest_name = Column(String(120), nullable=False)
    guest_email = Column(String(255), nullable=False)
    guest_phone = Column(String(30), nullable=False)
    special_requests = Column(Text, nullable=True)
    promo_code_used = Column(String(40), nullable=True)
    subtotal_price = Column(Float, nullable=False)
    discount_amount = Column(Float, default=0.0, nullable=False)
    total_price = Column(Float, nullable=False)
    status = Column(String(20), default="confirmed", nullable=False, index=True)
    # statuses: pending, confirmed, checked_in, completed, cancelled
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    user = relationship("User", back_populates="bookings")
    items = relationship("BookingItem", back_populates="booking", cascade="all, delete-orphan")


class BookingItem(Base):
    __tablename__ = "booking_items"

    id = Column(Integer, primary_key=True, index=True)
    booking_id = Column(Integer, ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False, index=True)
    room_id = Column(Integer, ForeignKey("rooms.id", ondelete="CASCADE"), nullable=False, index=True)
    check_in = Column(Date, nullable=False, index=True)
    check_out = Column(Date, nullable=False, index=True)
    nights = Column(Integer, nullable=False)
    guests_count = Column(Integer, nullable=False)
    price_per_night = Column(Float, nullable=False)
    extras_price = Column(Float, default=0.0, nullable=False)
    include_breakfast = Column(Boolean, default=False, nullable=False)
    include_transfer = Column(Boolean, default=False, nullable=False)
    include_late_checkout = Column(Boolean, default=False, nullable=False)
    line_total = Column(Float, nullable=False)

    booking = relationship("Booking", back_populates="items")
    room = relationship("Room", back_populates="booking_items")
