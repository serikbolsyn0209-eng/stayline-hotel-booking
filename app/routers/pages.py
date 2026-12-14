from datetime import date, timedelta
import math
from typing import Optional

from fastapi import APIRouter, Cookie, Depends, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import String, and_, cast, func, or_
from sqlalchemy.orm import Session, joinedload

from app.config import APP_DIR, EXTRA_SERVICES
from app.database import get_db
from app.i18n.translations import (
    SUPPORTED_LANGS,
    get_js_i18n,
    get_translator,
    localize_amenity,
    localize_field,
    localize_status,
    pluralize_nights,
    tr,
)
from app.models.booking import Booking, BookingItem
from app.models.cart import CartItem
from app.models.category import Category
from app.models.favorite import Favorite
from app.models.promo import PromoCode
from app.models.review import Review
from app.models.room import Room
from app.models.user import User
from app.security import get_current_user_optional
from app.services.booking_service import (
    ACTIVE_BOOKING_STATUSES,
    build_room_rating_summary,
    calculate_item_pricing,
    get_booked_ranges,
)

router = APIRouter(include_in_schema=False)
templates = Jinja2Templates(directory=str(APP_DIR / "templates"))


def _base_context(
    request: Request,
    db: Session,
    current_user: Optional[User],
    lang_cookie: Optional[str],
) -> dict:
    lang, t = get_translator(lang_cookie)
    cart_count = 0
    favorite_ids: set[int] = set()
    if current_user:
        cart_count = db.query(func.count(CartItem.id)).filter(CartItem.user_id == current_user.id).scalar() or 0
        favorite_ids = {
            f.room_id for f in db.query(Favorite.room_id).filter(Favorite.user_id == current_user.id).all()
        }
    return {
        "request": request,
        "user": current_user,
        "lang": lang,
        "t": t,
        "tr": lambda key, **kw: tr(lang, key, **kw),
        "loc": lambda obj, field: localize_field(obj, field, lang),
        "loc_amenity": lambda name: localize_amenity(name, lang),
        "loc_status": lambda st: localize_status(st, lang),
        "fmt_nights": lambda n: pluralize_nights(n, lang),
        "js_i18n": get_js_i18n(lang),
        "cart_count": cart_count,
        "favorite_ids": favorite_ids,
        "extra_services": EXTRA_SERVICES,
        "today": date.today().isoformat(),
        "tomorrow": (date.today() + timedelta(days=1)).isoformat(),
        "default_checkout": (date.today() + timedelta(days=3)).isoformat(),
    }


@router.get("/lang/{code}")
def switch_language(code: str, request: Request):
    lang = code if code in SUPPORTED_LANGS else "ru"
    referer = request.headers.get("referer") or "/"
    response = RedirectResponse(url=referer, status_code=302)
    response.set_cookie("lang", lang, max_age=60 * 60 * 24 * 365, samesite="lax")
    return response


@router.get("/", response_class=HTMLResponse)
def home_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
    lang: Optional[str] = Cookie(default="ru"),
):
    ctx = _base_context(request, db, current_user, lang)
    categories = db.query(Category).order_by(Category.id.asc()).all()
    featured_rooms = (
        db.query(Room)
        .options(joinedload(Room.category))
        .filter(Room.is_available.is_(True))
        .order_by(Room.average_rating.desc(), Room.id.asc())
        .limit(6)
        .all()
    )
    active_promos = (
        db.query(PromoCode)
        .filter(PromoCode.is_active.is_(True), PromoCode.valid_until >= date.today())
        .limit(3)
        .all()
    )
    ctx.update(
        {
            "categories": categories,
            "featured_rooms": featured_rooms,
            "active_promos": active_promos,
        }
    )
    return templates.TemplateResponse(request=request, name="index.html", context=ctx)


@router.get("/rooms", response_class=HTMLResponse)
def catalog_page(
    request: Request,
    search: Optional[str] = Query(default=None),
    category_id: Optional[str] = Query(default=None),
    min_price: Optional[str] = Query(default=None),
    max_price: Optional[str] = Query(default=None),
    guests: Optional[str] = Query(default=None),
    amenity: Optional[str] = Query(default=None),
    check_in: Optional[str] = Query(default=None),
    check_out: Optional[str] = Query(default=None),
    sort_by: str = Query(default="newest"),
    page: int = Query(default=1, ge=1),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
    lang: Optional[str] = Cookie(default="ru"),
):
    ctx = _base_context(request, db, current_user, lang)
    active_lang = ctx["lang"]
    categories = db.query(Category).order_by(Category.id.asc()).all()

    cat_int = int(category_id) if category_id and category_id.isdigit() else None
    guests_int = int(guests) if guests and guests.isdigit() else None
    min_p = float(min_price) if min_price and min_price.replace(".", "", 1).isdigit() else None
    max_p = float(max_price) if max_price and max_price.replace(".", "", 1).isdigit() else None

    ci_date = None
    co_date = None
    date_error = None
    if check_in and check_out:
        try:
            ci_date = date.fromisoformat(check_in)
            co_date = date.fromisoformat(check_out)
            if co_date <= ci_date:
                date_error = tr(active_lang, "err_checkout_after")
                ci_date = co_date = None
        except ValueError:
            date_error = tr(active_lang, "err_invalid_date")

    query = db.query(Room).options(joinedload(Room.category)).filter(Room.is_available.is_(True))
    if search and search.strip():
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
    if cat_int:
        query = query.filter(Room.category_id == cat_int)
    if min_p is not None:
        query = query.filter(Room.price_per_night >= min_p)
    if max_p is not None:
        query = query.filter(Room.price_per_night <= max_p)
    if guests_int:
        query = query.filter(Room.capacity >= guests_int)
    if amenity and amenity.strip():
        query = query.filter(Room.amenities.ilike(f"%{amenity.strip()}%"))

    if ci_date and co_date:
        busy_ids = (
            db.query(BookingItem.room_id)
            .join(Booking, Booking.id == BookingItem.booking_id)
            .filter(
                Booking.status.in_(ACTIVE_BOOKING_STATUSES),
                and_(BookingItem.check_in < co_date, BookingItem.check_out > ci_date),
            )
            .distinct()
            .subquery()
        )
        query = query.filter(~Room.id.in_(busy_ids))

    sort_map = {
        "newest": Room.created_at.desc(),
        "price_asc": Room.price_per_night.asc(),
        "price_desc": Room.price_per_night.desc(),
        "rating": Room.average_rating.desc(),
        "capacity": Room.capacity.desc(),
    }
    query = query.order_by(sort_map.get(sort_by, Room.created_at.desc()), Room.id.asc())

    per_page = 6
    total = query.count()
    pages = max(1, math.ceil(total / per_page))
    page = min(page, pages)
    rooms = query.offset((page - 1) * per_page).limit(per_page).all()

    ctx.update(
        {
            "categories": categories,
            "rooms": rooms,
            "total": total,
            "page": page,
            "pages": pages,
            "date_error": date_error,
            "filters": {
                "search": search or "",
                "category_id": cat_int,
                "min_price": min_price or "",
                "max_price": max_price or "",
                "guests": guests_int or "",
                "amenity": amenity or "",
                "check_in": check_in or "",
                "check_out": check_out or "",
                "sort_by": sort_by,
            },
            "amenity_options": ["Wi-Fi", "Завтрак", "Парковка", "Кондиционер", "Бассейн", "Рабочая зона"],
        }
    )
    return templates.TemplateResponse(request=request, name="rooms.html", context=ctx)


@router.get("/rooms/{room_id}", response_class=HTMLResponse)
def room_detail_page(
    room_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
    lang: Optional[str] = Cookie(default="ru"),
):
    ctx = _base_context(request, db, current_user, lang)
    active_lang = ctx["lang"]
    room = (
        db.query(Room)
        .options(joinedload(Room.category))
        .filter(Room.id == room_id)
        .first()
    )
    if not room:
        ctx.update({"status_code": 404, "message": "Room not found." if active_lang == "en" else ("Нөмір табылмады." if active_lang == "kz" else "Гостиничный номер не найден.")})
        return templates.TemplateResponse(request=request, name="error.html", context=ctx, status_code=404)

    reviews = (
        db.query(Review)
        .options(joinedload(Review.user))
        .filter(Review.room_id == room_id)
        .order_by(Review.created_at.desc())
        .all()
    )
    booked_ranges = get_booked_ranges(db, room_id)
    rating_summary = build_room_rating_summary(room_id, reviews, lang=active_lang)
    ctx.update({"room": room, "reviews": reviews, "booked_ranges": booked_ranges, "rating_summary": rating_summary})
    return templates.TemplateResponse(request=request, name="room_detail.html", context=ctx)


@router.get("/cart", response_class=HTMLResponse)
def cart_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
    lang: Optional[str] = Cookie(default="ru"),
):
    if not current_user:
        return RedirectResponse(url="/login?next=/cart", status_code=302)
    ctx = _base_context(request, db, current_user, lang)
    raw_items = (
        db.query(CartItem)
        .options(joinedload(CartItem.room))
        .filter(CartItem.user_id == current_user.id)
        .order_by(CartItem.created_at.desc())
        .all()
    )
    cart_lines = []
    subtotal = 0.0
    for item in raw_items:
        nights, extras, line_total = calculate_item_pricing(
            item.room.price_per_night,
            item.check_in,
            item.check_out,
            item.include_breakfast,
            item.include_transfer,
            item.include_late_checkout,
        )
        subtotal += line_total
        cart_lines.append(
            {
                "item": item,
                "nights": nights,
                "extras": extras,
                "line_total": line_total,
            }
        )
    ctx.update({"cart_lines": cart_lines, "subtotal": round(subtotal, 2)})
    return templates.TemplateResponse(request=request, name="cart.html", context=ctx)


@router.get("/account", response_class=HTMLResponse)
def account_page(
    request: Request,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
    lang: Optional[str] = Cookie(default="ru"),
):
    if not current_user:
        return RedirectResponse(url="/login?next=/account", status_code=302)
    ctx = _base_context(request, db, current_user, lang)

    b_query = (
        db.query(Booking)
        .options(joinedload(Booking.items).joinedload(BookingItem.room))
        .filter(Booking.user_id == current_user.id)
    )
    if status_filter:
        b_query = b_query.filter(Booking.status == status_filter)
    bookings = b_query.order_by(Booking.created_at.desc()).all()

    favorites = (
        db.query(Favorite)
        .options(joinedload(Favorite.room).joinedload(Room.category))
        .filter(Favorite.user_id == current_user.id)
        .order_by(Favorite.created_at.desc())
        .all()
    )
    ctx.update(
        {
            "bookings": bookings,
            "favorites": [f.room for f in favorites if f.room],
            "status_filter": status_filter or "",
            "today_date": date.today(),
        }
    )
    return templates.TemplateResponse(request=request, name="account.html", context=ctx)


@router.get("/bookings/{booking_id}/voucher", response_class=HTMLResponse)
def voucher_page(
    booking_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
    lang: Optional[str] = Cookie(default="ru"),
):
    if not current_user:
        return RedirectResponse(url=f"/login?next=/bookings/{booking_id}/voucher", status_code=302)
    ctx = _base_context(request, db, current_user, lang)
    active_lang = ctx["lang"]
    booking = (
        db.query(Booking)
        .options(joinedload(Booking.items).joinedload(BookingItem.room))
        .filter(Booking.id == booking_id)
        .first()
    )
    if not booking or (booking.user_id != current_user.id and current_user.role != "admin"):
        msg = "Booking voucher not found." if active_lang == "en" else ("Брондау ваучері табылмады." if active_lang == "kz" else "Ваучер бронирования не найден.")
        ctx.update({"status_code": 404, "message": msg})
        return templates.TemplateResponse(request=request, name="error.html", context=ctx, status_code=404)
    ctx.update({"booking": booking})
    return templates.TemplateResponse(request=request, name="voucher.html", context=ctx)


@router.get("/login", response_class=HTMLResponse)
def login_page(
    request: Request,
    next: str = Query(default="/"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
    lang: Optional[str] = Cookie(default="ru"),
):
    if current_user:
        return RedirectResponse(url=next, status_code=302)
    ctx = _base_context(request, db, current_user, lang)
    ctx.update({"next_url": next})
    return templates.TemplateResponse(request=request, name="login.html", context=ctx)


@router.get("/register", response_class=HTMLResponse)
def register_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
    lang: Optional[str] = Cookie(default="ru"),
):
    if current_user:
        return RedirectResponse(url="/account", status_code=302)
    ctx = _base_context(request, db, current_user, lang)
    return templates.TemplateResponse(request=request, name="register.html", context=ctx)


@router.get("/admin", response_class=HTMLResponse)
def admin_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
    lang: Optional[str] = Cookie(default="ru"),
):
    if not current_user:
        return RedirectResponse(url="/login?next=/admin", status_code=302)
    ctx = _base_context(request, db, current_user, lang)
    active_lang = ctx["lang"]
    if current_user.role != "admin":
        msg = "Access denied: administrators only." if active_lang == "en" else ("Қолжетімділік жабық: тек әкімшілерге арналған." if active_lang == "kz" else "Доступ запрещён: панель доступна только администраторам.")
        ctx.update({"status_code": 403, "message": msg})
        return templates.TemplateResponse(request=request, name="error.html", context=ctx, status_code=403)

    categories = db.query(Category).order_by(Category.id.asc()).all()
    rooms = db.query(Room).options(joinedload(Room.category)).order_by(Room.id.desc()).all()
    bookings = (
        db.query(Booking)
        .options(joinedload(Booking.items).joinedload(BookingItem.room))
        .order_by(Booking.created_at.desc())
        .all()
    )
    promos = db.query(PromoCode).order_by(PromoCode.id.desc()).all()
    reviews = (
        db.query(Review)
        .options(joinedload(Review.user), joinedload(Review.room))
        .order_by(Review.created_at.desc())
        .all()
    )

    revenue = (
        db.query(func.coalesce(func.sum(Booking.total_price), 0.0))
        .filter(Booking.status.in_(("confirmed", "checked_in", "completed")))
        .scalar()
        or 0.0
    )
    total_users = db.query(func.count(User.id)).scalar() or 0
    popular_cats = (
        db.query(Category.name, func.count(BookingItem.id))
        .join(Room, Room.category_id == Category.id)
        .join(BookingItem, BookingItem.room_id == Room.id)
        .join(Booking, Booking.id == BookingItem.booking_id)
        .filter(Booking.status != "cancelled")
        .group_by(Category.name)
        .order_by(func.count(BookingItem.id).desc())
        .all()
    )

    ctx.update(
        {
            "categories": categories,
            "rooms": rooms,
            "bookings": bookings,
            "promos": promos,
            "reviews": reviews,
            "stats": {
                "total_rooms": len(rooms),
                "total_bookings": len(bookings),
                "total_users": total_users,
                "revenue": round(float(revenue), 2),
                "popular_cats": popular_cats,
            },
        }
    )
    return templates.TemplateResponse(request=request, name="admin.html", context=ctx)
