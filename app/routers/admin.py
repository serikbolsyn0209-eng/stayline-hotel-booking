from datetime import date
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.booking import Booking, BookingItem
from app.models.category import Category
from app.models.review import Review
from app.models.room import Room
from app.models.user import User
from app.routers.bookings import _serialize_booking
from app.schemas.booking import BookingRead, BookingStatusUpdate
from app.security import require_admin
from app.services.email_service import send_email_notification

router = APIRouter(prefix="/api/admin", tags=["Администрирование и аналитика"])


@router.get("/stats")
def get_admin_stats(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Сводная аналитика платформы: выручка, число броней, популярные категории, ближайшие заезды."""
    total_rooms = db.query(func.count(Room.id)).scalar() or 0
    total_users = db.query(func.count(User.id)).scalar() or 0
    total_bookings = db.query(func.count(Booking.id)).scalar() or 0
    active_bookings = (
        db.query(func.count(Booking.id))
        .filter(Booking.status.in_(("pending", "confirmed", "checked_in")))
        .scalar()
        or 0
    )
    revenue = (
        db.query(func.coalesce(func.sum(Booking.total_price), 0.0))
        .filter(Booking.status.in_(("confirmed", "checked_in", "completed")))
        .scalar()
        or 0.0
    )

    popular_categories = (
        db.query(Category.name, func.count(BookingItem.id).label("bookings_count"))
        .join(Room, Room.category_id == Category.id)
        .join(BookingItem, BookingItem.room_id == Room.id)
        .join(Booking, Booking.id == BookingItem.booking_id)
        .filter(Booking.status != "cancelled")
        .group_by(Category.name)
        .order_by(func.count(BookingItem.id).desc())
        .all()
    )

    upcoming = (
        db.query(BookingItem)
        .options(joinedload(BookingItem.booking), joinedload(BookingItem.room))
        .join(Booking, Booking.id == BookingItem.booking_id)
        .filter(
            Booking.status.in_(("confirmed", "checked_in")),
            BookingItem.check_in >= date.today(),
        )
        .order_by(BookingItem.check_in.asc())
        .limit(8)
        .all()
    )

    return {
        "total_rooms": total_rooms,
        "total_users": total_users,
        "total_bookings": total_bookings,
        "active_bookings": active_bookings,
        "total_revenue": round(float(revenue), 2),
        "popular_categories": [
            {"category": name, "count": cnt} for name, cnt in popular_categories
        ],
        "upcoming_checkins": [
            {
                "booking_code": u.booking.booking_code,
                "guest_name": u.booking.guest_name,
                "room_title": u.room.title,
                "room_number": u.room.room_number,
                "check_in": u.check_in.isoformat(),
                "check_out": u.check_out.isoformat(),
                "status": u.booking.status,
            }
            for u in upcoming
        ],
    }


@router.get("/bookings", response_model=List[BookingRead])
def list_all_bookings(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Список всех бронирований платформы (только администратор)."""
    bookings = (
        db.query(Booking)
        .options(joinedload(Booking.items).joinedload(BookingItem.room))
        .order_by(Booking.created_at.desc())
        .all()
    )
    return [_serialize_booking(b) for b in bookings]


@router.patch("/bookings/{booking_id}/status", response_model=BookingRead)
def update_booking_status(
    booking_id: int,
    payload: BookingStatusUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Изменить статус бронирования и уведомить гостя по email (только администратор)."""
    booking = (
        db.query(Booking)
        .options(joinedload(Booking.items).joinedload(BookingItem.room))
        .filter(Booking.id == booking_id)
        .first()
    )
    if not booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Бронирование не найдено.")

    booking.status = payload.status
    db.commit()
    db.refresh(booking)

    send_email_notification(
        recipient=booking.guest_email,
        subject=f"StayLine: Статус бронирования {booking.booking_code} обновлён",
        body=(
            f"Здравствуйте, {booking.guest_name}!\n\n"
            f"Статус вашего бронирования {booking.booking_code} изменён на: {booking.status}."
        ),
    )
    return _serialize_booking(booking)


@router.get("/reviews")
def list_all_reviews(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Список всех отзывов для модерации (только администратор)."""
    reviews = (
        db.query(Review)
        .options(joinedload(Review.user), joinedload(Review.room))
        .order_by(Review.created_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "user_name": r.user.full_name if r.user else "Гость",
            "room_title": r.room.title if r.room else "—",
            "rating": r.rating,
            "comment": r.comment,
            "created_at": r.created_at.isoformat(),
        }
        for r in reviews
    ]
