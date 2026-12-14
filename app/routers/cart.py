from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.cart import CartItem
from app.models.room import Room
from app.models.user import User
from app.schemas.cart import CartItemCreate, CartItemRead, CartItemUpdate, CartSummaryRead
from app.security import get_current_user
from app.services.booking_service import calculate_item_pricing, has_date_overlap

router = APIRouter(prefix="/api/cart", tags=["Корзина бронирований"])


def _serialize_cart(items: list[CartItem]) -> CartSummaryRead:
    result_items = []
    subtotal = 0.0
    for item in items:
        nights, extras, line_total = calculate_item_pricing(
            price_per_night=item.room.price_per_night,
            check_in=item.check_in,
            check_out=item.check_out,
            include_breakfast=item.include_breakfast,
            include_transfer=item.include_transfer,
            include_late_checkout=item.include_late_checkout,
        )
        subtotal += line_total
        result_items.append(
            CartItemRead(
                id=item.id,
                room_id=item.room_id,
                room_title=item.room.title,
                room_number=item.room.room_number,
                room_image=item.room.image_url,
                price_per_night=item.room.price_per_night,
                check_in=item.check_in,
                check_out=item.check_out,
                nights=nights,
                guests_count=item.guests_count,
                include_breakfast=item.include_breakfast,
                include_transfer=item.include_transfer,
                include_late_checkout=item.include_late_checkout,
                extras_price=extras,
                line_total=line_total,
            )
        )
    return CartSummaryRead(
        items=result_items,
        items_count=len(result_items),
        subtotal=round(subtotal, 2),
    )


@router.get("", response_model=CartSummaryRead)
def get_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Получить текущую корзину бронирований пользователя."""
    items = (
        db.query(CartItem)
        .options(joinedload(CartItem.room))
        .filter(CartItem.user_id == current_user.id)
        .order_by(CartItem.created_at.desc())
        .all()
    )
    return _serialize_cart(items)


@router.post("/items", response_model=CartSummaryRead, status_code=status.HTTP_201_CREATED)
def add_to_cart(
    payload: CartItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Добавить номер в корзину с проверкой вместимости и защитой от пересечения дат (Anti-Overbooking)."""
    room = db.query(Room).filter(Room.id == payload.room_id, Room.is_available.is_(True)).first()
    if not room:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Выбранный номер не найден или временно недоступен.",
        )

    if payload.guests_count > room.capacity:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Максимальная вместимость этого номера — {room.capacity} гост(ей).",
        )

    if has_date_overlap(db, room.id, payload.check_in, payload.check_out):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="На выбранные даты этот номер уже забронирован. Пожалуйста, выберите другой период.",
        )

    # Check overlap within user's own cart for the same room
    cart_conflict = (
        db.query(CartItem)
        .filter(
            CartItem.user_id == current_user.id,
            CartItem.room_id == room.id,
            CartItem.check_in < payload.check_out,
            CartItem.check_out > payload.check_in,
        )
        .first()
    )
    if cart_conflict:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Этот номер уже находится в вашей корзине на пересекающиеся даты.",
        )

    item = CartItem(
        user_id=current_user.id,
        room_id=payload.room_id,
        check_in=payload.check_in,
        check_out=payload.check_out,
        guests_count=payload.guests_count,
        include_breakfast=payload.include_breakfast,
        include_transfer=payload.include_transfer,
        include_late_checkout=payload.include_late_checkout,
    )
    db.add(item)
    db.commit()

    return get_cart(current_user=current_user, db=db)


@router.put("/items/{item_id}", response_model=CartSummaryRead)
def update_cart_item(
    item_id: int,
    payload: CartItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Изменить даты, количество гостей или дополнительные услуги для позиции в корзине."""
    item = (
        db.query(CartItem)
        .options(joinedload(CartItem.room))
        .filter(CartItem.id == item_id, CartItem.user_id == current_user.id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Позиция в корзине не найдена.")

    new_check_in = payload.check_in or item.check_in
    new_check_out = payload.check_out or item.check_out
    new_guests = payload.guests_count if payload.guests_count is not None else item.guests_count

    if new_check_in < date.today():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Дата заезда не может быть в прошлом.",
        )
    if new_check_out <= new_check_in:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Дата выезда должна быть строго позже даты заезда.",
        )
    if new_guests > item.room.capacity:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Максимальная вместимость номера — {item.room.capacity} гост(ей).",
        )
    if has_date_overlap(db, item.room_id, new_check_in, new_check_out):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Выбранные даты для этого номера уже заняты.",
        )

    item.check_in = new_check_in
    item.check_out = new_check_out
    item.guests_count = new_guests
    if payload.include_breakfast is not None:
        item.include_breakfast = payload.include_breakfast
    if payload.include_transfer is not None:
        item.include_transfer = payload.include_transfer
    if payload.include_late_checkout is not None:
        item.include_late_checkout = payload.include_late_checkout

    db.commit()
    return get_cart(current_user=current_user, db=db)


@router.delete("/items/{item_id}", response_model=CartSummaryRead)
def remove_cart_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Удалить позицию из корзины."""
    item = (
        db.query(CartItem)
        .filter(CartItem.id == item_id, CartItem.user_id == current_user.id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Позиция в корзине не найдена.")
    db.delete(item)
    db.commit()
    return get_cart(current_user=current_user, db=db)


@router.delete("/clear")
def clear_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Очистить корзину пользователя."""
    db.query(CartItem).filter(CartItem.user_id == current_user.id).delete()
    db.commit()
    return {"message": "Корзина очищена."}
