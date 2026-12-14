from typing import List, Optional

from fastapi import APIRouter, Cookie, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.i18n.translations import tr
from app.models.favorite import Favorite
from app.models.room import Room
from app.models.user import User
from app.schemas.room import RoomRead
from app.security import get_current_user

router = APIRouter(prefix="/api/favorites", tags=["Избранное (Wishlist)"])


@router.get("", response_model=List[RoomRead])
def list_favorites(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Список избранных номеров пользователя."""
    favs = (
        db.query(Favorite)
        .options(joinedload(Favorite.room).joinedload(Room.category))
        .filter(Favorite.user_id == current_user.id)
        .order_by(Favorite.created_at.desc())
        .all()
    )
    return [RoomRead.model_validate(f.room) for f in favs if f.room]


@router.post("/toggle/{room_id}")
def toggle_favorite(
    room_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    lang: Optional[str] = Cookie(default="ru"),
):
    """Добавить или удалить номер из списка избранного."""
    room = db.query(Room).filter(Room.id == room_id).first()
    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Номер не найден.")

    existing = (
        db.query(Favorite)
        .filter(Favorite.user_id == current_user.id, Favorite.room_id == room_id)
        .first()
    )
    if existing:
        db.delete(existing)
        db.commit()
        return {"room_id": room_id, "is_favorite": False, "message": tr(lang, "fav_msgs.removed")}

    db.add(Favorite(user_id=current_user.id, room_id=room_id))
    db.commit()
    return {"room_id": room_id, "is_favorite": True, "message": tr(lang, "fav_msgs.added")}
