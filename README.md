# StayLine — Платформа для онлайн-бронирования гостиничных номеров

Полнофункциональное веб-приложение и REST API на базе **FastAPI**, разработанное в рамках курсовой работы по дисциплине «Веб-программирование» (Вариант №3).

## Технологический стек
- **Python 3.10+** / **FastAPI** / **Uvicorn**
- **Pydantic v2** — валидация входных данных, модели Create/Update/Read, кастомные валидаторы
- **SQLAlchemy 2.0** + **SQLite** (поддержка переключения на PostgreSQL через `DATABASE_URL`)
- **Jinja2** + адаптивный CSS3 + Vanilla JS (Fetch API)
- **OAuth2 + JWT (`python-jose`)** + хеширование паролей **`passlib[bcrypt]`**
- **Swagger UI (`/docs`)** и **ReDoc (`/redoc`)**

## Быстрый старт

### 1. Создание виртуального окружения и установка зависимостей
```bash
python -m venv venv
# Windows (PowerShell):
venv\Scripts\Activate.ps1
# Linux / macOS:
source venv/bin/activate

pip install -r requirements.txt
```

### 2. Наполнение базы данных тестовыми данными
```bash
python seed.py
```

### 3. Запуск сервера разработки
```bash
uvicorn app.main:app --reload
```

После запуска приложение доступно по адресам:
- Веб-сайт: `http://127.0.0.1:8000`
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`
- Админ-панель: `http://127.0.0.1:8000/admin`

## Тестовые учётные записи
| Роль | Email | Пароль |
|---|---|---|
| Администратор | `admin@stayline.local` | `Admin123!` |
| Гость (пользователь) | `guest@stayline.local` | `Guest123!` |
| Гость 2 | `alina@stayline.local` | `Guest123!` |

## Тестовые промокоды
- `WELCOME10` — скидка 10% (от 20 000 ₸)
- `STAY15` — скидка 15% (от 60 000 ₸)
- `VIP20` — скидка 20% (от 120 000 ₸)
