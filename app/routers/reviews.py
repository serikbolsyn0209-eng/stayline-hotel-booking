from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Cookie, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.review import Review
from app.models.room import Room
from app.models.user import User
from app.schemas.review import ReviewCreate, ReviewRead, ReviewUpdate, RoomRatingSummaryRead
from app.security import get_current_user
from app.services.booking_service import build_room_rating_summary, recalculate_room_rating

router = APIRouter(prefix="/api/reviews", tags=["Отзывы и рейтинги"])


def _serialize_review(r: Review, fallback_name: str = "Гость") -> ReviewRead:
    return ReviewRead(
        id=r.id,
        user_id=r.user_id,
        user_name=r.user.full_name if r.user else fallback_name,
        room_id=r.room_id,
        rating=r.rating,
        cleanliness_rating=r.cleanliness_rating or r.rating,
        comfort_rating=r.comfort_rating or r.rating,
        service_rating=r.service_rating or r.rating,
        location_rating=r.location_rating or r.rating,
        comment=r.comment,
        created_at=r.created_at,
        updated_at=r.updated_at,
    )


@router.get("/room/{room_id}", response_model=List[ReviewRead])
def list_room_reviews(room_id: int, db: Session = Depends(get_db)):
    """Получить все отзывы для конкретного номера."""
    reviews = (
        db.query(Review)
        .options(joinedload(Review.user))
        .filter(Review.room_id == room_id)
        .order_by(Review.created_at.desc())
        .all()
    )
    return [_serialize_review(r) for r in reviews]


@router.get("/room/{room_id}/summary", response_model=RoomRatingSummaryRead)
def get_room_rating_summary(
    room_id: int,
    db: Session = Depends(get_db),
    lang: Optional[str] = Cookie(default="ru"),
):
    """Получить сводный рейтинг номера и оценки гостей по 4 ключевым критериям."""
    room = db.query(Room).filter(Room.id == room_id).first()
    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Номер не найден.")
    reviews = db.query(Review).filter(Review.room_id == room_id).all()
    return build_room_rating_summary(room_id, reviews, lang=lang or "ru")


@router.post("/room/{room_id}", response_model=ReviewRead, status_code=status.HTTP_201_CREATED)
def create_review(
    room_id: int,
    payload: ReviewCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Оставить отзыв с общей оценкой и оценками по 4 критериям (Чистота, Комфорт, Сервис, Расположение)."""
    room = db.query(Room).filter(Room.id == room_id).first()
    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Номер не найден.")

    review = Review(
        user_id=current_user.id,
        room_id=room_id,
        rating=payload.rating,
        cleanliness_rating=payload.cleanliness_rating,
        comfort_rating=payload.comfort_rating,
        service_rating=payload.service_rating,
        location_rating=payload.location_rating,
        comment=payload.comment,
    )
    db.add(review)
    db.commit()
    db.refresh(review)
    recalculate_room_rating(db, room_id)

    return _serialize_review(review, fallback_name=current_user.full_name)


@router.put("/{review_id}", response_model=ReviewRead)
def update_review(
    review_id: int,
    payload: ReviewUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Редактировать собственный отзыв (или любой отзыв для администратора) с пересчётом рейтинга."""
    review = (
        db.query(Review)
        .options(joinedload(Review.user))
        .filter(Review.id == review_id)
        .first()
    )
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Отзыв не найден.")
    if review.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Вы можете редактировать только собственные отзывы.",
        )

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if value is not None:
            setattr(review, field, value)
    review.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(review)
    recalculate_room_rating(db, review.room_id)
    return _serialize_review(review, fallback_name=current_user.full_name)


@router.delete("/{review_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_review(
    review_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Удалить отзыв (владелец отзыва или администратор)."""
    review = db.query(Review).filter(Review.id == review_id).first()
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Отзыв не найден.")
    if review.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Нет прав для удаления отзыва.")

    room_id = review.room_id
    db.delete(review)
    db.commit()
    recalculate_room_rating(db, room_id)
