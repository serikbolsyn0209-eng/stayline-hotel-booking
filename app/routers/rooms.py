from datetime import date
import math
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import String, and_, cast, or_
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.booking import Booking, BookingItem
from app.models.category import Category
from app.models.room import Room
from app.models.user import User
from app.schemas.room import GalleryImageAction, PaginatedRoomsResponse, RoomCreate, RoomRead, RoomUpdate
from app.security import require_admin
from app.services.booking_service import ACTIVE_BOOKING_STATUSES, get_booked_ranges
from app.services.upload_service import save_room_image

router = APIRouter(prefix="/api/rooms", tags=["Каталог номеров"])


@router.get("", response_model=PaginatedRoomsResponse)
def list_rooms(
    search: Optional[str] = Query(default=None, description="Поиск по названию, описанию или виду"),
    category_id: Optional[int] = Query(default=None, ge=1),
    min_price: Optional[float] = Query(default=None, ge=0),
    max_price: Optional[float] = Query(default=None, ge=0),
    guests: Optional[int] = Query(default=None, ge=1, le=12),
    amenity: Optional[str] = Query(default=None, description="Фильтр по удобству (например, Wi-Fi)"),
    check_in: Optional[date] = Query(default=None),
    check_out: Optional[date] = Query(default=None),
    sort_by: str = Query(default="newest", pattern="^(newest|price_asc|price_desc|rating|capacity)$"),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=6, ge=1, le=50),
    include_unavailable: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    """Пагинированный каталог номеров с поиском, расширенной фильтрацией, проверкой свободных дат и сортировкой."""
    if check_in and check_out and check_out <= check_in:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Дата выезда должна быть позже даты заезда.",
        )

    query = db.query(Room).options(joinedload(Room.category))

    if not include_unavailable:
        query = query.filter(Room.is_available.is_(True))

    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Room.title.ilike(term),
                Room.description.ilike(term),
                Room.view_type.ilike(term),
                Room.amenities.ilike(term),
                cast(Room.translations, String).ilike(term),
            )
        )

    if category_id:
        query = query.filter(Room.category_id == category_id)
    if min_price is not None:
        query = query.filter(Room.price_per_night >= min_price)
    if max_price is not None:
        query = query.filter(Room.price_per_night <= max_price)
    if guests:
        query = query.filter(Room.capacity >= guests)
    if amenity:
        query = query.filter(Room.amenities.ilike(f"%{amenity.strip()}%"))

    if check_in and check_out:
        busy_room_ids = (
            db.query(BookingItem.room_id)
            .join(Booking, Booking.id == BookingItem.booking_id)
            .filter(
                Booking.status.in_(ACTIVE_BOOKING_STATUSES),
                and_(
                    BookingItem.check_in < check_out,
                    BookingItem.check_out > check_in,
                ),
            )
            .distinct()
            .subquery()
        )
        query = query.filter(~Room.id.in_(busy_room_ids))

    sort_map = {
        "newest": Room.created_at.desc(),
        "price_asc": Room.price_per_night.asc(),
        "price_desc": Room.price_per_night.desc(),
        "rating": Room.average_rating.desc(),
        "capacity": Room.capacity.desc(),
    }
    query = query.order_by(sort_map[sort_by], Room.id.asc())

    total = query.count()
    pages = max(1, math.ceil(total / per_page))
    items = query.offset((page - 1) * per_page).limit(per_page).all()

    return PaginatedRoomsResponse(
        items=[RoomRead.model_validate(r) for r in items],
        total=total,
        page=page,
        per_page=per_page,
        pages=pages,
    )


@router.get("/{room_id}", response_model=RoomRead)
def get_room(room_id: int, db: Session = Depends(get_db)):
    """Получить подробную информацию о конкретном гостиничном номере."""
    room = (
        db.query(Room)
        .options(joinedload(Room.category))
        .filter(Room.id == room_id)
        .first()
    )
    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Номер не найден.")
    return room


@router.get("/{room_id}/booked-dates")
def get_room_booked_dates(room_id: int, db: Session = Depends(get_db)):
    """Получить список занятых диапазонов дат для календаря доступности номера."""
    room = db.query(Room).filter(Room.id == room_id).first()
    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Номер не найден.")
    return {"room_id": room_id, "booked_ranges": get_booked_ranges(db, room_id)}


@router.post("", response_model=RoomRead, status_code=status.HTTP_201_CREATED)
def create_room(
    payload: RoomCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Создать новый гостиничный номер (только администратор)."""
    cat = db.query(Category).filter(Category.id == payload.category_id).first()
    if not cat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Указанная категория не найдена.")
    dup = db.query(Room).filter(Room.room_number == payload.room_number).first()
    if dup:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Номер комнаты {payload.room_number} уже существует.",
        )

    room = Room(**payload.model_dump())
    db.add(room)
    db.commit()
    db.refresh(room)
    return db.query(Room).options(joinedload(Room.category)).filter(Room.id == room.id).first()


@router.put("/{room_id}", response_model=RoomRead)
def update_room(
    room_id: int,
    payload: RoomUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Обновить параметры номера (только администратор)."""
    room = db.query(Room).filter(Room.id == room_id).first()
    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Номер не найден.")

    updates = payload.model_dump(exclude_unset=True)
    if "category_id" in updates:
        cat = db.query(Category).filter(Category.id == updates["category_id"]).first()
        if not cat:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Указанная категория не найдена.")
    if "room_number" in updates:
        dup = (
            db.query(Room)
            .filter(Room.room_number == updates["room_number"], Room.id != room_id)
            .first()
        )
        if dup:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Номер комнаты {updates['room_number']} уже занят другим номером.",
            )

    for field, value in updates.items():
        setattr(room, field, value)
    db.commit()
    db.refresh(room)
    return db.query(Room).options(joinedload(Room.category)).filter(Room.id == room.id).first()


@router.post("/{room_id}/upload-image", response_model=RoomRead)
async def upload_room_photo(
    room_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Загрузить новое главное изображение для номера (только администратор)."""
    room = db.query(Room).filter(Room.id == room_id).first()
    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Номер не найден.")

    image_url = await save_room_image(file)
    room.image_url = image_url
    db.commit()
    db.refresh(room)
    return db.query(Room).options(joinedload(Room.category)).filter(Room.id == room.id).first()


@router.post("/{room_id}/gallery", response_model=RoomRead)
async def add_room_gallery_photos(
    room_id: int,
    files: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Загрузить одно или несколько дополнительных изображений в галерею номера (только администратор)."""
    room = db.query(Room).filter(Room.id == room_id).first()
    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Номер не найден.")
    if not files:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Не выбрано ни одного файла.")

    current_gallery = room.gallery_list
    for f in files:
        saved_url = await save_room_image(f)
        if saved_url != room.image_url and saved_url not in current_gallery:
            current_gallery.append(saved_url)

    room.gallery_urls = ",".join(current_gallery) if current_gallery else None
    db.commit()
    db.refresh(room)
    return db.query(Room).options(joinedload(Room.category)).filter(Room.id == room.id).first()


@router.post("/{room_id}/gallery/set-main", response_model=RoomRead)
def set_main_gallery_photo(
    room_id: int,
    payload: GalleryImageAction,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Сделать выбранное фото из галереи главным изображением номера (только администратор)."""
    room = db.query(Room).filter(Room.id == room_id).first()
    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Номер не найден.")

    target = payload.image_url.strip()
    all_imgs = room.all_images
    if target not in all_imgs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Фото не найдено в галерее номера.")

    if target != room.image_url:
        old_main = room.image_url
        new_gallery = [u for u in room.gallery_list if u != target]
        if old_main and old_main not in new_gallery:
            new_gallery.insert(0, old_main)
        room.image_url = target
        room.gallery_urls = ",".join(new_gallery) if new_gallery else None
        db.commit()
        db.refresh(room)

    return db.query(Room).options(joinedload(Room.category)).filter(Room.id == room.id).first()


@router.delete("/{room_id}/gallery", response_model=RoomRead)
def delete_gallery_photo(
    room_id: int,
    payload: GalleryImageAction,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Удалить фотографию из галереи или заменить главное фото следующим в списке (только администратор)."""
    room = db.query(Room).filter(Room.id == room_id).first()
    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Номер не найден.")

    target = payload.image_url.strip()
    all_imgs = room.all_images
    if target not in all_imgs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Фото не найдено в галерее номера.")
    if len(all_imgs) <= 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="У номера должно оставаться хотя бы одно изображение.",
        )

    gallery = [u for u in room.gallery_list if u != target]
    if target == room.image_url:
        room.image_url = gallery.pop(0)

    room.gallery_urls = ",".join(gallery) if gallery else None
    db.commit()
    db.refresh(room)
    return db.query(Room).options(joinedload(Room.category)).filter(Room.id == room.id).first()


@router.delete("/{room_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_room(
    room_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Удалить номер из каталога (только администратор)."""
    room = db.query(Room).filter(Room.id == room_id).first()
    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Номер не найден.")
    db.delete(room)
    db.commit()
