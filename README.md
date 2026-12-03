# AQUASPA

Монорепозиторий премиального SPA-комплекса: публичный сайт, онлайн-запись и административная панель. Интерфейс продукта — на русском языке.

## Текущий статус

Выполнен этап 1: структура backend, настройки Pydantic v2, async SQLAlchemy 2.0, SQLite PRAGMA на каждом соединении, BEGIN IMMEDIATE для писательских транзакций, полная первая Alembic-миграция, модели данных, идемпотентный seed и CLI создания владельца.

## Локальная подготовка backend

Требуется Python 3.12.

Из корня репозитория:

    cp .env.example .env
    python3.12 -m venv .venv
    . .venv/bin/activate
    pip install -r backend/requirements.txt

Затем перейти в каталог backend и выполнить:

    cd backend
    alembic upgrade head
    python -m app.cli seed
    python -m app.cli create-admin
    uvicorn app.main:app --reload

API health endpoint доступен по адресу http://127.0.0.1:8000/health. В development документация FastAPI доступна по адресу http://127.0.0.1:8000/docs. В production /docs, /redoc и /openapi.json отключаются.

Тесты этапа 1:

    cd backend
    pytest

## Команды CLI

- python -m app.cli seed — безопасно повторно добавить стартовые категории, услуги, помещения, мастеров, графики, допы и видеослоты.
- python -m app.cli create-admin — интерактивно создать владельца; пароль от 12 символов хранится только в виде Argon2-хэша.

Схему БД вручную не создавать. Используйте Alembic:

    cd backend
    alembic upgrade head
    alembic downgrade -1

## Конфигурация

Скопируйте .env.example в .env. Основные переменные:

| Переменная | Назначение | Значение по умолчанию |
|---|---|---|
| APP_ENV | development, test или production | development |
| DATABASE_URL | SQLite через aiosqlite | sqlite+aiosqlite:///./aquaspa.db |
| SECRET_KEY | секрет приложения | только development-значение |
| CURRENCY | код валюты | RUB |
| SALON_TIMEZONE | IANA-таймзона салона | Europe/Moscow |
| CORS_ORIGINS | разрешённые frontend origins | localhost:5173 и localhost:5174 |
| POLICY_VERSION | версия политики согласия | 2026-12-03 |
| HEALTH_NOTES_RETENTION_DAYS | срок хранения заметок о здоровье | 30 |

Для production задайте случайный SECRET_KEY длиной не менее 32 символов и только HTTPS CORS origins.

## Структура этапа 1

    .
    ├── backend/
    │   ├── app/
    │   │   ├── main.py
    │   │   ├── config.py
    │   │   ├── database.py
    │   │   ├── cli.py
    │   │   ├── models/
    │   │   ├── schemas/
    │   │   ├── routers/
    │   │   ├── services/
    │   │   └── security/
    │   ├── alembic/
    │   │   └── versions/
    │   ├── tests/
    │   ├── requirements.txt
    │   ├── requirements.lock
    │   └── pyproject.toml
    ├── docs/
    │   └── DECISIONS.md
    ├── .env.example
    └── .gitignore

## Безопасность и этапность

Модели не содержат пароль по умолчанию. Seed не создаёт администратора. Схема создаётся Alembic-миграциями, а не create_all. SQLite writer transaction использует BEGIN IMMEDIATE, чтобы критическая операция могла захватить write lock до проверки доступности. Клиентские цены и слот-сервис будут реализованы только на backend в этапе 2.

Полный security checklist (JWT cookie, refresh, CSRF, rate limits, аудит, загрузки, CSP/HSTS, маскирование PII, уведомления и retention health_notes) будет добавлен и привязан к конкретным файлам на этапе 5 после реализации соответствующих модулей. Неприменённые требования не считаются выполненными.

## Аудит зависимостей

После установки зависимостей:

    pip install pip-audit
    pip-audit -r backend/requirements.lock

Frontend npm audit команды появятся вместе с npm lock-файлами на этапах 3 и 4.
