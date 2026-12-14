from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import APP_DIR, UPLOAD_DIR
from app.database import Base, engine, ensure_schema_migrations
import app.models  # noqa: F401  # ensure all ORM models are registered
from app.routers import (
    admin,
    auth,
    bookings,
    cart,
    categories,
    favorites,
    pages,
    promos,
    reviews,
    rooms,
)

# Create database tables and apply safe column migrations on startup
Base.metadata.create_all(bind=engine)
ensure_schema_migrations()
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="StayLine — Платформа для онлайн-бронирования гостиничных номеров",
    description=(
        "REST API и веб-приложение на базе FastAPI, SQLAlchemy, Pydantic v2 и Jinja2. "
        "Реализует каталог номеров, поиск и фильтрацию по свободным датам, защиту от двойного бронирования "
        "(Anti-Overbooking), корзину, оформление бронирования с промокодами, детализированные отзывы, "
        "избранное и панель администратора."
    ),
    version="1.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")


@app.exception_handler(RequestValidationError)
async def custom_validation_exception_handler(request: Request, exc: RequestValidationError):
    """Форматированный ответ HTTP 422 с понятным описанием ошибок валидации Pydantic."""
    errors = []
    for err in exc.errors():
        loc = " -> ".join(str(x) for x in err.get("loc", []) if x != "body")
        errors.append(
            {
                "field": loc or "request",
                "message": err.get("msg", "Некорректное значение"),
                "type": err.get("type", "validation_error"),
            }
        )
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": "Ошибка валидации входных данных.",
            "errors": errors,
        },
    )


# Register API routers
app.include_router(auth.router)
app.include_router(categories.router)
app.include_router(rooms.router)
app.include_router(cart.router)
app.include_router(bookings.router)
app.include_router(reviews.router)
app.include_router(favorites.router)
app.include_router(promos.router)
app.include_router(admin.router)

# Register Jinja2 Web UI router
app.include_router(pages.router)
