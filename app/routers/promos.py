from typing import List, Optional

from fastapi import APIRouter, Cookie, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.promo import PromoCode
from app.models.user import User
from app.schemas.promo import (
    PromoCreate,
    PromoRead,
    PromoUpdate,
    PromoValidateRequest,
    PromoValidateResponse,
)
from app.security import require_admin
from app.services.booking_service import validate_promo_code

router = APIRouter(prefix="/api/promos", tags=["Промокоды и скидки"])


@router.post("/validate", response_model=PromoValidateResponse)
def check_promo(
    payload: PromoValidateRequest,
    db: Session = Depends(get_db),
    lang: Optional[str] = Cookie(default="ru"),
):
    """Проверить действительность промокода и рассчитать скидку."""
    promo, discount, msg = validate_promo_code(db, payload.code, payload.subtotal, lang=lang or "ru")
    if not promo:
        return PromoValidateResponse(
            valid=False,
            code=payload.code.strip().upper(),
            discount_percent=0.0,
            discount_amount=0.0,
            final_total=round(payload.subtotal, 2),
            message=msg,
        )
    return PromoValidateResponse(
        valid=True,
        code=promo.code,
        discount_percent=promo.discount_percent,
        discount_amount=discount,
        final_total=round(max(0.0, payload.subtotal - discount), 2),
        message=msg,
    )


@router.get("", response_model=List[PromoRead])
def list_promos(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Получить все промокоды (только администратор)."""
    return db.query(PromoCode).order_by(PromoCode.id.desc()).all()


@router.get("/{promo_id}", response_model=PromoRead)
def get_promo(
    promo_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Получить подробные данные одного промокода (только администратор)."""
    promo = db.query(PromoCode).filter(PromoCode.id == promo_id).first()
    if not promo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Промокод не найден.")
    return promo


@router.post("", response_model=PromoRead, status_code=status.HTTP_201_CREATED)
def create_promo(
    payload: PromoCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Создать новый промокод (только администратор)."""
    exists = db.query(PromoCode).filter(PromoCode.code == payload.code).first()
    if exists:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Промокод с таким кодом уже существует.",
        )
    promo = PromoCode(**payload.model_dump())
    db.add(promo)
    db.commit()
    db.refresh(promo)
    return promo


@router.put("/{promo_id}", response_model=PromoRead)
def update_promo(
    promo_id: int,
    payload: PromoUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Редактировать существующий промокод (только администратор)."""
    promo = db.query(PromoCode).filter(PromoCode.id == promo_id).first()
    if not promo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Промокод не найден.")

    updates = payload.model_dump(exclude_unset=True)
    if "code" in updates and updates["code"]:
        dup = (
            db.query(PromoCode)
            .filter(PromoCode.code == updates["code"], PromoCode.id != promo_id)
            .first()
        )
        if dup:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Промокод «{updates['code']}» уже существует.",
            )

    for field, value in updates.items():
        setattr(promo, field, value)
    db.commit()
    db.refresh(promo)
    return promo


@router.post("/{promo_id}/toggle", response_model=PromoRead)
def toggle_promo(
    promo_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Активировать или деактивировать промокод (только администратор)."""
    promo = db.query(PromoCode).filter(PromoCode.id == promo_id).first()
    if not promo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Промокод не найден.")
    promo.is_active = not promo.is_active
    db.commit()
    db.refresh(promo)
    return promo


@router.delete("/{promo_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_promo(
    promo_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Удалить промокод (только администратор)."""
    promo = db.query(PromoCode).filter(PromoCode.id == promo_id).first()
    if not promo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Промокод не найден.")
    db.delete(promo)
    db.commit()
