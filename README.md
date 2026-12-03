# AQUASPA

Монорепозиторий премиального SPA-комплекса: публичный сайт, онлайн-запись и административная панель. Интерфейс продукта — на русском языке.

## Текущий статус

Выполнены этапы 1–4: backend API и безопасность, общий пакет дизайн-токенов, React-клиент и Vue 3 административная панель с авторизацией, управлением бронированиями, листом ожидания, ресурсами, графиками, блокировками, медиа, настройками и аудитом. Docker/Nginx и production deployment остаются на этапе 5.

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

## Локальная подготовка frontend

Требуется Node.js 20.18+ и npm 10.8+.

Из корня репозитория:

    npm install
    cp frontend-client/.env.example frontend-client/.env
    npm run dev:client

Для административной панели используйте отдельный терминал и команду `npm run dev:admin`; интерфейс откроется на http://localhost:5174.

React-клиент откроется на http://localhost:5173. Vite проксирует /api и /media на backend http://127.0.0.1:8000. Поэтому сначала запустите backend по инструкциям выше, затем frontend.

Проверки клиента:

    npm run build:client
    npm run build:admin
    npm run test:client

Генерация TypeScript API типов из OpenAPI (backend должен быть запущен, development OpenAPI включён):

    npm run gen:api

Для production prerender главной страницы, sitemap.xml и robots.txt создаются в ходе client build. Укажите VITE_PUBLIC_WEB_URL, VITE_SALON_PHONE, VITE_SALON_ADDRESS, VITE_SALON_MAP_URL и VITE_SALON_HOURS в окружении frontend build.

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
| PUBLIC_WEB_URL | абсолютный адрес сайта для уведомлений и ссылок записи | http://localhost:5173 |
| CORS_ORIGINS | разрешённые frontend origins | localhost:5173 и localhost:5174 |
| POLICY_VERSION | версия политики согласия | 2026-12-03 |
| HEALTH_NOTES_RETENTION_DAYS | срок хранения заметок о здоровье | 30 |

Для production задайте случайный SECRET_KEY длиной не менее 32 символов и только HTTPS CORS origins.

## Структура монорепозитория после этапа 4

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
    ├── frontend-admin/\n    │   ├── src/\n    │   └── package.json\n    ├── frontend-client/
    │   ├── src/
    │   │   ├── api/
    │   │   ├── components/
    │   │   ├── features/booking/
    │   │   ├── pages/
    │   │   └── styles.css
    │   ├── scripts/
    │   └── package.json
    ├── packages/
    │   └── design-tokens/
    ├── .github/workflows/
    │   └── client-check.yml
    ├── docs/
    │   └── DECISIONS.md
    ├── .env.example
    └── .gitignore

## Безопасность и этапность

Модели не содержат пароль по умолчанию. Seed не создаёт администратора. Схема создаётся Alembic-миграциями, а не create_all. SQLite writer transaction использует BEGIN IMMEDIATE, чтобы критическая операция могла захватить write lock до проверки доступности. Клиентские цены и слот-сервис будут реализованы только на backend в этапе 2.

Реализовано в backend на этапах 1–2:
- SQLite PRAGMA WAL, foreign_keys, busy_timeout, synchronous и write-транзакция BEGIN IMMEDIATE — app/database.py; конкурентная проверка — tests/test_database.py и tests/test_booking_services.py.
- Серверный расчёт стоимости/длительности, проверка слотов и коллизий, pending TTL, лимит 3 активных будущих брони на телефон, Idempotency-Key, токен гостя и переходы статусов — services/slots.py, services/bookings.py.
- Argon2, JWT access/refresh в HttpOnly cookie, ротация и отзыв сессий, блокировка после серии ошибок — services/auth.py, security/tokens.py, models/security.py, routers/admin_auth.py.
- CSRF double-submit, role dependency, CORS allowlist, CSP, HSTS в production, X-Frame-Options, nosniff, Referrer-Policy и запрет кэширования путей с токенами — security/dependencies.py, security/headers.py, main.py.
- SlowAPI availability 60/min, booking 5/hour, waitlist 5/hour, login 5/min — routers/public.py, routers/admin_auth.py, security/rate_limit.py.
- Загрузка по сигнатуре, UUID, streaming и лимиты 50/5 МБ — services/uploads.py и routers/admin.py.
- Маскирование телефонов в списках, health_notes только в карточке брони, retention — security/pii.py, routers/admin.py, services/background.py.
- Уведомления через console и SMTP, лист ожидания без автоматического резервирования — services/notifications.py и services/waitlist.py.

Остаются требования этапа 5: Nginx security headers и Range media delivery, Docker, инфраструктурная эксплуатация, lock-файлы и финальный checklist. Неприменённые требования не считаются выполненными.

## Аудит зависимостей

После установки зависимостей:

    pip install pip-audit
    pip-audit -r backend/requirements.lock

Для frontend после установки npm dependencies:

    npm audit --omit=dev

Команда gen:api генерирует frontend-client/src/api/openapi.d.ts из запущенного FastAPI OpenAPI. На этапе 5 будут добавлены итоговые npm lock-файлы и единый запуск монорепозитория.
