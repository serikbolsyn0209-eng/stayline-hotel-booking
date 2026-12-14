import json
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import DATABASE_URL
from app.i18n.seed_translations import CATEGORY_TRANSLATIONS, PROMO_TRANSLATIONS, ROOM_GALLERIES, ROOM_TRANSLATIONS

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def ensure_schema_migrations() -> None:
    """Safely add newly introduced columns and backfill default KZ/EN translations without data loss."""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())

    with engine.begin() as conn:
        if "reviews" in tables:
            existing_cols = {col["name"] for col in inspector.get_columns("reviews")}
            review_additions = [
                ("cleanliness_rating", "INTEGER NOT NULL DEFAULT 5"),
                ("comfort_rating", "INTEGER NOT NULL DEFAULT 5"),
                ("service_rating", "INTEGER NOT NULL DEFAULT 5"),
                ("location_rating", "INTEGER NOT NULL DEFAULT 5"),
                ("updated_at", "DATETIME"),
            ]
            for col_name, col_def in review_additions:
                if col_name not in existing_cols:
                    conn.execute(text(f"ALTER TABLE reviews ADD COLUMN {col_name} {col_def}"))

        for tbl in ("categories", "rooms", "promo_codes"):
            if tbl in tables:
                cols = {col["name"] for col in inspector.get_columns(tbl)}
                if "translations" not in cols:
                    conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN translations JSON"))

        # Backfill KZ/EN translations on existing seeded rows if empty/null
        if "categories" in tables:
            for slug, tr_obj in CATEGORY_TRANSLATIONS.items():
                conn.execute(
                    text(
                        "UPDATE categories SET translations = :tr "
                        "WHERE slug = :slug AND (translations IS NULL OR translations = '' OR translations = '{}')"
                    ),
                    {"tr": json.dumps(tr_obj, ensure_ascii=False), "slug": slug},
                )
        if "rooms" in tables:
            for num, tr_obj in ROOM_TRANSLATIONS.items():
                conn.execute(
                    text(
                        "UPDATE rooms SET translations = :tr "
                        "WHERE room_number = :num AND (translations IS NULL OR translations = '' OR translations = '{}')"
                    ),
                    {"tr": json.dumps(tr_obj, ensure_ascii=False), "num": num},
                )
            for num, gal_csv in ROOM_GALLERIES.items():
                conn.execute(
                    text(
                        "UPDATE rooms SET gallery_urls = :gal "
                        "WHERE room_number = :num AND (gallery_urls IS NULL OR gallery_urls = '')"
                    ),
                    {"gal": gal_csv, "num": num},
                )
        if "promo_codes" in tables:
            for code, tr_obj in PROMO_TRANSLATIONS.items():
                conn.execute(
                    text(
                        "UPDATE promo_codes SET translations = :tr "
                        "WHERE code = :code AND (translations IS NULL OR translations = '' OR translations = '{}')"
                    ),
                    {"tr": json.dumps(tr_obj, ensure_ascii=False), "code": code},
                )


def get_db():
    """FastAPI dependency yielding a SQLAlchemy database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
