# AQUASPA

AQUASPA — премиальный SPA-комплекс с публичным сайтом, онлайн-записью и административной CMS. Интерфейс продукта на русском языке. Проект построен как реальное full-stack приложение для портфолио: каталог редактируется через админку, медиа загружаются на файловое хранилище проекта, а заявки проходят полный сценарий бронирования без подключения эквайринга.

## Возможности

- **Публичный сайт:** React 18, TypeScript, Vite, адаптивный luxury UI, SEO metadata, JSON-LD, sitemap/robots, карточки услуг с фотографиями и видео.
- **Онлайн-запись:** выбор ритуала, даты и доступного слота, дополнительные опции, мастер, контакты гостя, подтверждение и ссылка отмены. Оплата не списывается — платёжный шлюз намеренно не подключён.
- **Административная CMS:** обзор, бронирования, лист ожидания, разделы каталога, услуги, медиатека, промо-блоки, мастера, помещения, дополнения, расписания, блокировки, настройки салона и журнал аудита.
- **Медиатека:** локальная загрузка JPG/PNG/WebP и MP4/WebM; сервер генерирует имена файлов, проверяет сигнатуры и размер, хранит содержимое в каталоге проекта и метаданные/связи в SQLite.
- **Backend:** FastAPI, SQLAlchemy 2, SQLite/aiosqlite, Alembic, JWT cookie sessions, CSRF, Argon2, ограничения входа, audit log.
- **Production baseline:** Docker Compose, Nginx, persistent volume, health checks, security headers, CI для backend, Windows/Python 3.13, frontend и Docker images.

## Требования

- Python **3.12 или 3.13**.
- Node.js **22.12+** (рекомендуется Node 24 LTS), npm **10.8+**.
- Для Docker-развёртывания — Docker Engine/Desktop и Docker Compose v2.

## Быстрый запуск на Windows (PowerShell)

Предполагается, что репозиторий клонирован в `F:\SPA`. Команды нужно выполнять в указанном порядке.

### 1. Backend

В первом окне PowerShell:

```powershell
cd F:\SPA
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python --version
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.lock

if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
}
(Get-Content .env) -replace 'COOKIE_SECURE=true', 'COOKIE_SECURE=false' | Set-Content .env
# Для салона во Вьетнаме дополнительно укажи в .env:
# CURRENCY=VND
# SALON_TIMEZONE=Asia/Ho_Chi_Minh
# PHONE_DEFAULT_REGION=VN

cd backend
python -m alembic upgrade head
python -m app.cli seed
python -m app.cli create-admin
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Для Python 3.12 замени `py -3.13` на `py -3.12`. При запрете запуска Activate.ps1 разреши выполнение только в этом окне PowerShell:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Не закрывай первое окно: в нём работает API. Медиа при локальной разработке хранятся в `backend\media`.

### 2. Публичный сайт и административная панель

Во втором окне PowerShell из корня проекта:

```powershell
cd F:\SPA
npm ci
if (-not (Test-Path frontend-client/.env)) {
    Copy-Item frontend-client/.env.example frontend-client/.env
}
if (-not (Test-Path frontend-admin/.env)) {
    Copy-Item frontend-admin/.env.example frontend-admin/.env
}
npm run dev:client
```

Команда `npm run dev:client` запускает оба Vite-приложения: публичный React-сайт на порту 5173 и Vue-админку на внутреннем порту 5174. Админка проксируется через origin публичного сайта, поэтому в браузере используй единый адрес **http://localhost:5173/admin/**. Не запускай `npm run dev:admin` параллельно с этим сценарием. Не закрывай окно PowerShell, пока работаешь с интерфейсами.

Для входа используй email и пароль, введённые в шаге `create-admin`.

## Локальная разработка на Linux/macOS

Из корня репозитория:

```sh
cp .env.example .env
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r backend/requirements.lock
```

Для локального HTTP поставь в `.env` `COOKIE_SECURE=false`, затем:

```sh
cd backend
python -m alembic upgrade head
python -m app.cli seed
python -m app.cli create-admin
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Из корня репозитория выполни `npm ci`, затем `npm run dev:client`: команда поднимет публичный сайт и админку. Используй адрес `http://localhost:5173/admin/`.

## Адреса локального стенда

| Часть | Адрес |
|---|---|
| Публичный сайт | http://localhost:5173 |
| Админ-панель | http://localhost:5173/admin/ |
| API health | http://127.0.0.1:8000/health |
| API docs (development) | http://127.0.0.1:8000/docs |

## Как работать с CMS и медиатекой

1. Войди в административную панель.
2. Открой **Разделы каталога** и создай категорию: название, уникальный slug, описание, сортировка и публикация.
3. Открой **Медиатека** и загрузи JPG/PNG/WebP или MP4/WebM. В браузере доступен preview, alt-текст можно редактировать.
4. Открой **Услуги** → **Новая услуга**. Заполни категорию, slug, название, описание, длительность, цену и параметры записи.
5. В блоке **Фото и видео услуги** выбери загруженные материалы или добавь новые. Сохрани карточку.
6. Открой публичный сайт: новый раздел и услуга появляются в каталоге, а медиа — в карточке услуги.

Лимиты на текущем backend: изображение до 5 МБ, видео до 50 МБ. Поддерживаются JPEG, PNG, WebP, MP4 и WebM. SVG и произвольные файлы намеренно не принимаются.

Относительный `MEDIA_ROOT=media` привязан к каталогу backend, поэтому файлы не теряются из-за текущей рабочей папки терминала. В Docker Compose используется volume `aquaspa_data` и путь `/data/media`.

## Проверки и качество

Из корня репозитория:

```sh
npm run build:client
npm run build:admin
npm run test:client
```

Backend:

```sh
cd backend
python -m pytest
python -m alembic upgrade head
```

В GitHub Actions выполняются frontend type-check/build/tests, backend tests на Python 3.12, Windows tests на Python 3.13 с миграциями, проверка Compose и сборка API/web Docker images.

Для технического ревью см. [отчёт аудита кода](docs/CODE_AUDIT.md) и [матрицу качества портфолио](docs/PORTFOLIO_QUALITY.md). Production deployment и backup/restore — [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Production через Docker Compose

```sh
cp .env.production.example .env
# Настрой SECRET_KEY, HTTPS origin/URL, часовой пояс, CURRENCY и PHONE_DEFAULT_REGION (VN для Вьетнама).
docker compose --env-file .env up -d --build
docker compose exec api python -m app.cli seed
docker compose exec api python -m app.cli create-admin
docker compose ps
```

Nginx публикуется на порту 8080 по умолчанию. Стек нужно размещать за доверенным HTTPS reverse proxy/load balancer; не открывай HTTP-порт напрямую в интернет. Используй Secure cookies, случайный SECRET_KEY длиной 32+ символов, корректный CORS allowlist и резервные копии как базы SQLite, так и media. Не выполняй `docker compose down -v`, если нужно сохранить persistent volume.

## Важные ограничения

- Эквайринг, проведение платежей, возвраты и фискализация не реализованы. Пользовательский сценарий заканчивается созданием бронирования без списания денег.
- SQLite предназначен для одного API instance с умеренной конкуренцией записи. Не запускай несколько API реплик на общей SQLite базе.
- Email/SMS-уведомления требуют настроенного SMTP/провайдера. Без конфигурации бронь всё равно сохраняется, но отправка уведомления не гарантируется.
- Для реального публичного запуска отдельно настрой TLS, мониторинг, резервное копирование вне хоста, контроль свободного места и процедуру отката релиза.

## Структура

```text
.
├── backend/
│   ├── app/
│   ├── alembic/
│   ├── tests/
│   ├── media/
│   └── requirements.lock
├── frontend-client/
├── frontend-admin/
├── packages/design-tokens/
├── docker/
├── docs/
│   ├── DEPLOYMENT.md
│   └── PORTFOLIO_QUALITY.md
├── .github/workflows/client-check.yml
├── docker-compose.yml
├── package.json
└── .env.production.example
```
