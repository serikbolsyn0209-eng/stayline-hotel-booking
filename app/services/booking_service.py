from datetime import date
from typing import List, Optional, Tuple
import secrets
import string

from fastapi import HTTPException, status
from sqlalchemy import and_
from sqlalchemy.orm import Session

from app.config import EXTRA_SERVICES
from app.i18n.translations import pluralize_reviews, tr
from app.models.booking import Booking, BookingItem
from app.models.promo import PromoCode
from app.models.review import Review
from app.models.room import Room


ACTIVE_BOOKING_STATUSES = ("pending", "confirmed", "checked_in")


def build_room_rating_summary(room_id: int, reviews: List[Review], lang: str = "ru") -> dict:
    """Compute overall score and per-criterion satisfaction percentages for a room."""
    total = len(reviews)
    avg_rating = round(sum(r.rating for r in reviews) / total, 1) if total else 0.0

    criteria_defs = [
        ("cleanliness", "cleanliness_rating"),
        ("comfort", "comfort_rating"),
        ("service", "service_rating"),
        ("location", "location_rating"),
    ]
    criteria = []
    for key, attr in criteria_defs:
        if total:
            vals = [getattr(r, attr, None) or r.rating for r in reviews]
            c_avg = round(sum(vals) / total, 2)
            pct = int(round((c_avg / 5.0) * 100))
        else:
            c_avg = 0.0
            pct = 0
        criteria.append(
            {
                "key": key,
                "label": tr(lang, f"criteria.{key}"),
                "average": c_avg,
                "percent": pct,
                "reviews_count": total,
                "reviews_label": pluralize_reviews(total, lang),
            }
        )

    return {
        "room_id": room_id,
        "average_rating": avg_rating,
        "reviews_count": total,
        "reviews_label": pluralize_reviews(total, lang),
        "criteria": criteria,
    }


def calculate_item_pricing(
    price_per_night: float,
    check_in: date,
    check_out: date,
    include_breakfast: bool = False,
    include_transfer: bool = False,
    include_late_checkout: bool = False,
) -> Tuple[int, float, float]:
    """Return (nights, extras_price, line_total)."""
    nights = (check_out - check_in).days
    if nights < 1:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Дата выезда должна быть строго позже даты заезда.",
        )

    extras_price = 0.0
    if include_breakfast:
        extras_price += EXTRA_SERVICES["breakfast"]["price_per_night"] * nights
    if include_transfer:
        extras_price += EXTRA_SERVICES["transfer"]["price_per_night"]
    if include_late_checkout:
        extras_price += EXTRA_SERVICES["late_checkout"]["price_per_night"]

    line_total = round(price_per_night * nights + extras_price, 2)
    return nights, round(extras_price, 2), line_total


def has_date_overlap(
    db: Session,
    room_id: int,
    check_in: date,
    check_out: date,
) -> bool:
    """
    Anti-Overbooking check: two date intervals [A_in, A_out) and [B_in, B_out)
    overlap strictly when A_in < B_out AND A_out > B_in.
    """
    conflict = (
        db.query(BookingItem)
        .join(Booking, Booking.id == BookingItem.booking_id)
        .filter(
            BookingItem.room_id == room_id,
            Booking.status.in_(ACTIVE_BOOKING_STATUSES),
            and_(
                BookingItem.check_in < check_out,
                BookingItem.check_out > check_in,
            ),
        )
        .first()
    )
    return conflict is not None


def get_booked_ranges(db: Session, room_id: int) -> List[dict]:
    """Return all upcoming active booked ranges for a room."""
    today = date.today()
    items = (
        db.query(BookingItem)
        .join(Booking, Booking.id == BookingItem.booking_id)
        .filter(
            BookingItem.room_id == room_id,
            Booking.status.in_(ACTIVE_BOOKING_STATUSES),
            BookingItem.check_out >= today,
        )
        .order_by(BookingItem.check_in.asc())
        .all()
    )
    return [
        {"check_in": i.check_in.isoformat(), "check_out": i.check_out.isoformat()}
        for i in items
    ]


def validate_promo_code(
    db: Session,
    code: str,
    subtotal: float,
    lang: str = "ru",
) -> Tuple[Optional[PromoCode], float, str]:
    """Validate promo code and return (promo_obj_or_None, discount_amount, localized_message)."""
    normalized = code.strip().upper()
    promo = db.query(PromoCode).filter(PromoCode.code == normalized).first()
    if not promo:
        return None, 0.0, tr(lang, "promo_msgs.not_found")
    if not promo.is_active:
        return None, 0.0, tr(lang, "promo_msgs.inactive")
    if promo.valid_until < date.today():
        return None, 0.0, tr(lang, "promo_msgs.expired")
    if promo.current_uses >= promo.max_uses:
        return None, 0.0, tr(lang, "promo_msgs.limit")
    if subtotal < promo.min_order_amount:
        amt = f"{promo.min_order_amount:,.0f}".replace(",", " ")
        return None, 0.0, tr(lang, "promo_msgs.min_amount", amount=amt)

    discount = round(subtotal * (promo.discount_percent / 100.0), 2)
    return (
        promo,
        discount,
        tr(lang, "promo_msgs.applied", code=promo.code, pct=f"{promo.discount_percent:.0f}"),
    )


def generate_booking_code() -> str:
    alphabet = string.ascii_uppercase + string.digits
    token = "".join(secrets.choice(alphabet) for _ in range(6))
    return f"SL-{date.today().strftime('%y%m')}-{token}"


def recalculate_room_rating(db: Session, room_id: int) -> None:
    reviews = db.query(Review).filter(Review.room_id == room_id).all()
    room = db.query(Room).filter(Room.id == room_id).first()
    if not room:
        return
    if not reviews:
        room.average_rating = 0.0
        room.reviews_count = 0
    else:
        room.reviews_count = len(reviews)
        room.average_rating = round(sum(r.rating for r in reviews) / len(reviews), 2)
    db.add(room)
    db.commit()
