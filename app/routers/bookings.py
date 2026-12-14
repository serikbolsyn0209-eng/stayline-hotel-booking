from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.booking import Booking, BookingItem
from app.models.cart import CartItem
from app.models.user import User
from app.schemas.booking import BookingCheckoutRequest, BookingItemRead, BookingRead
from app.security import get_current_user
from app.services.booking_service import (
    calculate_item_pricing,
    generate_booking_code,
    has_date_overlap,
    validate_promo_code,
)
from app.services.email_service import send_email_notification

router = APIRouter(prefix="/api/bookings", tags=["Бронирования"])


def _serialize_booking(booking: Booking) -> BookingRead:
    return BookingRead(
        id=booking.id,
        booking_code=booking.booking_code,
        user_id=booking.user_id,
        guest_name=booking.guest_name,
        guest_email=booking.guest_email,
        guest_phone=booking.guest_phone,
        special_requests=booking.special_requests,
        promo_code_used=booking.promo_code_used,
        subtotal_price=booking.subtotal_price,
        discount_amount=booking.discount_amount,
        total_price=booking.total_price,
        status=booking.status,
        created_at=booking.created_at,
        items=[
            BookingItemRead(
                id=i.id,
                room_id=i.room_id,
                room_title=i.room.title if i.room else None,
                room_number=i.room.room_number if i.room else None,
                check_in=i.check_in,
                check_out=i.check_out,
                nights=i.nights,
                guests_count=i.guests_count,
                price_per_night=i.price_per_night,
                extras_price=i.extras_price,
                include_breakfast=i.include_breakfast,
                include_transfer=i.include_transfer,
                include_late_checkout=i.include_late_checkout,
                line_total=i.line_total,
            )
            for i in booking.items
        ],
    )


@router.post("/checkout", response_model=BookingRead, status_code=status.HTTP_201_CREATED)
def checkout_booking(
    payload: BookingCheckoutRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Оформление бронирования из корзины с финальной проверкой дат, промокодом и отправкой email-уведомления."""
    cart_items = (
        db.query(CartItem)
        .options(joinedload(CartItem.room))
        .filter(CartItem.user_id == current_user.id)
        .all()
    )
    if not cart_items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Корзина пуста. Добавьте хотя бы один номер перед оформлением.",
        )

    computed_lines = []
    subtotal = 0.0

    for ci in cart_items:
        if not ci.room or not ci.room.is_available:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Номер «{ci.room.title if ci.room else ci.room_id}» больше недоступен.",
            )
        if has_date_overlap(db, ci.room_id, ci.check_in, ci.check_out):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"К сожалению, номер «{ci.room.title}» уже занят на даты {ci.check_in} — {ci.check_out}.",
            )
        nights, extras, line_total = calculate_item_pricing(
            price_per_night=ci.room.price_per_night,
            check_in=ci.check_in,
            check_out=ci.check_out,
            include_breakfast=ci.include_breakfast,
            include_transfer=ci.include_transfer,
            include_late_checkout=ci.include_late_checkout,
        )
        subtotal += line_total
        computed_lines.append((ci, nights, extras, line_total))

    subtotal = round(subtotal, 2)
    discount_amount = 0.0
    promo_code_used = None
    promo_obj = None

    if payload.promo_code and payload.promo_code.strip():
        promo_obj, discount_amount, msg = validate_promo_code(db, payload.promo_code, subtotal)
        if not promo_obj:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
        promo_code_used = promo_obj.code

    total_price = round(max(0.0, subtotal - discount_amount), 2)

    booking = Booking(
        booking_code=generate_booking_code(),
        user_id=current_user.id,
        guest_name=payload.guest_name,
        guest_email=payload.guest_email,
        guest_phone=payload.guest_phone,
        special_requests=payload.special_requests,
        promo_code_used=promo_code_used,
        subtotal_price=subtotal,
        discount_amount=discount_amount,
        total_price=total_price,
        status="confirmed",
    )
    db.add(booking)
    db.flush()

    for ci, nights, extras, line_total in computed_lines:
        db.add(
            BookingItem(
                booking_id=booking.id,
                room_id=ci.room_id,
                check_in=ci.check_in,
                check_out=ci.check_out,
                nights=nights,
                guests_count=ci.guests_count,
                price_per_night=ci.room.price_per_night,
                extras_price=extras,
                include_breakfast=ci.include_breakfast,
                include_transfer=ci.include_transfer,
                include_late_checkout=ci.include_late_checkout,
                line_total=line_total,
            )
        )

    if promo_obj:
        promo_obj.current_uses += 1

    db.query(CartItem).filter(CartItem.user_id == current_user.id).delete()
    db.commit()

    full_booking = (
        db.query(Booking)
        .options(joinedload(Booking.items).joinedload(BookingItem.room))
        .filter(Booking.id == booking.id)
        .first()
    )

    rooms_summary = "\n".join(
        f" - {i.room.title} (№{i.room.room_number}): {i.check_in} — {i.check_out} ({i.nights} ноч., {i.guests_count} гост.) — {i.line_total:,.0f} ₸"
        for i in full_booking.items
    )
    send_email_notification(
        recipient=full_booking.guest_email,
        subject=f"StayLine: Подтверждение бронирования {full_booking.booking_code}",
        body=(
            f"Здравствуйте, {full_booking.guest_name}!\n\n"
            f"Ваше бронирование {full_booking.booking_code} успешно подтверждено.\n"
            f"Состав бронирования:\n{rooms_summary}\n\n"
            f"Сумма без скидки: {full_booking.subtotal_price:,.0f} ₸\n"
            f"Скидка: {full_booking.discount_amount:,.0f} ₸\n"
            f"Итого к оплате: {full_booking.total_price:,.0f} ₸\n\n"
            f"Благодарим за выбор StayLine!"
        ),
    )

    return _serialize_booking(full_booking)


@router.get("/my", response_model=List[BookingRead])
def get_my_bookings(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """История бронирований текущего пользователя с фильтрацией по статусу."""
    query = (
        db.query(Booking)
        .options(joinedload(Booking.items).joinedload(BookingItem.room))
        .filter(Booking.user_id == current_user.id)
    )
    if status_filter:
        query = query.filter(Booking.status == status_filter)
    bookings = query.order_by(Booking.created_at.desc()).all()
    return [_serialize_booking(b) for b in bookings]


@router.get("/{booking_id}", response_model=BookingRead)
def get_booking_detail(
    booking_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Детали конкретного бронирования (доступно владельцу или администратору)."""
    booking = (
        db.query(Booking)
        .options(joinedload(Booking.items).joinedload(BookingItem.room))
        .filter(Booking.id == booking_id)
        .first()
    )
    if not booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Бронирование не найдено.")
    if booking.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Нет доступа к этому бронированию.")
    return _serialize_booking(booking)


@router.post("/{booking_id}/cancel", response_model=BookingRead)
def cancel_booking(
    booking_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Самостоятельная отмена активного бронирования до даты заезда (освобождает занятые даты)."""
    booking = (
        db.query(Booking)
        .options(joinedload(Booking.items).joinedload(BookingItem.room))
        .filter(Booking.id == booking_id)
        .first()
    )
    if not booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Бронирование не найдено.")
    if booking.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Нет прав для отмены этой брони.")
    if booking.status in ("cancelled", "completed"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Невозможно отменить уже завершённое или отменённое бронирование.",
        )

    earliest_checkin = min((i.check_in for i in booking.items), default=date.today())
    if current_user.role != "admin" and earliest_checkin <= date.today():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Самостоятельная отмена невозможна в день заезда или позже. Обратитесь к администратору.",
        )

    booking.status = "cancelled"
    db.commit()
    db.refresh(booking)

    send_email_notification(
        recipient=booking.guest_email,
        subject=f"StayLine: Отмена бронирования {booking.booking_code}",
        body=f"Здравствуйте, {booking.guest_name}!\n\nВаше бронирование {booking.booking_code} отменено. Даты освобождены.",
    )
    return _serialize_booking(booking)
