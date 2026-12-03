# AQUASPA

Монорепозиторий премиального SPA-комплекса: публичный сайт, онлайн-запись и административная панель. Интерфейс продукта — на русском языке.

## Состав

- **Backend:** FastAPI, SQLAlchemy 2, SQLite/aiosqlite, Alembic, JWT cookies, CSRF, Argon2.
- **Публичный frontend:** React 18, TypeScript, Vite, React Query.
- **Административный frontend:** Vue 3, TypeScript, Vite.
- **Общие дизайн-токены:** Tailwind preset.
- **Production:** Docker Compose, Nginx, persistent volume для SQLite и media.

## Локальная разработка

Требуются Python 3.12 или 3.13, Node.js 20.18+ и npm 10.8+.

### Backend на Windows (PowerShell)

Команды рассчитаны на запуск из корневой папки репозитория:

```powershell
cd F:\SPA
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python --version
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.lock
Copy-Item .env.example .env
# Для локального HTTP включите cookies без Secure-флага (только для разработки).
(Get-Content .env) -replace 'COOKIE_SECURE=true', 'COOKIE_SECURE=false' | Set-Content .env
python -m alembic upgrade head
python -m app.cli seed
python -m app.cli create-admin
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Если PowerShell блокирует активацию окружения, разрешите её только для текущего окна терминала и повторите команду активации:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Если репозиторий находится не в `F:\SPA`, сначала перейдите в свою фактическую папку проекта. Для Python 3.12 вместо `py -3.13` используйте `py -3.12`.

### Backend на Linux/macOS

```sh
cp .env.example .env
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r backend/requirements.lock
cd backend
python -m alembic upgrade head
python -m app.cli seed
python -m app.cli create-admin
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API health: http://127.0.0.1:8000/health. В development документация FastAPI: http://127.0.0.1:8000/docs.

### Frontend

Из корня репозитория в отдельном терминале:

```sh
npm ci
```

Для Windows PowerShell скопируйте пример настроек:

```powershell
Copy-Item frontend-client/.env.example frontend-client/.env
```

Для Linux/macOS:

```sh
cp frontend-client/.env.example frontend-client/.env
```

Запустите публичный сайт:

```sh
npm run dev:client
```

Публичный сайт: http://localhost:5173. Административная панель в отдельном терминале из корня проекта: `npm run dev:admin`, URL http://localhost:5174. Vite проксирует /api и /media на backend.

Проверки frontend:

```sh
npm run build:client
npm run build:admin
npm run test:client
```

Для генерации TypeScript API типов backend должен быть запущен с development OpenAPI: `npm run gen:api`.

## Production через Docker Compose

См. подробную инструкцию в [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

Краткий запуск:

```sh
cp .env.production.example .env
# Отредактируйте .env: секрет, HTTPS origin/URL, часовой пояс и данные салона.
docker compose --env-file .env up -d --build
docker compose exec api python -m app.cli seed
docker compose exec api python -m app.cli create-admin
docker compose ps
```

Compose публикует Nginx на порту 8080 по умолчанию. Обязательно поставьте стек за доверенным HTTPS reverse proxy/load balancer и не публикуйте HTTP-порт напрямую в интернет. Не удаляйте volume `aquaspa_data`: в нём база и пользовательские медиа. Для обновления используйте `docker compose --env-file .env up -d --build`, для остановки без удаления данных — `docker compose down`.

## Конфигурация

- Корневой `.env` — backend и Docker Compose.
- `frontend-client/.env` — локальная настройка Vite React.
- `frontend-admin/.env` — локальная настройка Vite Vue.
- `.env.production.example` — шаблон окружения production (скопировать в неотслеживаемый `.env`).

В production задайте случайный SECRET_KEY 32+ символов, HTTPS PUBLIC_ORIGIN и PUBLIC_WEB_URL, точную CORS allowlist, Secure cookies и корректную IANA timezone. Не храните секреты в git.

## Структура

```text
.
├── backend/
│   ├── app/
│   ├── alembic/
│   ├── tests/
│   ├── Dockerfile
│   ├── docker-entrypoint.sh
│   └── requirements.lock
├── frontend-client/
├── frontend-admin/
├── packages/design-tokens/
├── docker/
│   ├── frontend.Dockerfile
│   └── nginx.conf
├── docs/DEPLOYMENT.md
├── .github/workflows/client-check.yml
├── docker-compose.yml
├── package.json
└── .env.production.example
```

## Важные ограничения

SQLite рассчитан на один API instance с умеренной конкуренцией записи. Не масштабируйте несколько API контейнеров на общий SQLite volume. Для высокой нагрузки и нескольких реплик потребуется осознанная миграция на PostgreSQL и пересмотр SQLite-специфичных транзакций. Compose-конфигурация — односерверная отправная точка, а не HA-платформа.

Список операционных мер, резервное копирование и восстановление описаны в [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). Перед публичным запуском выполните checklist безопасности и протестируйте восстановление резервной копии.
, 'COOKIE_SECURE=false' | Set-Content .env
Set-Location backend
python -m alembic upgrade head
python -m app.cli seed
python -m app.cli create-admin
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Если PowerShell блокирует активацию окружения, разрешите её только для текущего окна терминала и повторите команду активации:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Если репозиторий находится не в `F:\SPA`, сначала перейдите в свою фактическую папку проекта. Для Python 3.12 вместо `py -3.13` используйте `py -3.12`.

### Backend на Linux/macOS

```sh
cp .env.example .env
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r backend/requirements.lock
cd backend
python -m alembic upgrade head
python -m app.cli seed
python -m app.cli create-admin
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API health: http://127.0.0.1:8000/health. В development документация FastAPI: http://127.0.0.1:8000/docs.

### Frontend

Из корня репозитория в отдельном терминале:

```sh
npm ci
```

Для Windows PowerShell скопируйте пример настроек:

```powershell
Copy-Item frontend-client/.env.example frontend-client/.env
```

Для Linux/macOS:

```sh
cp frontend-client/.env.example frontend-client/.env
```

Запустите публичный сайт:

```sh
npm run dev:client
```

Публичный сайт: http://localhost:5173. Административная панель в отдельном терминале из корня проекта: `npm run dev:admin`, URL http://localhost:5174. Vite проксирует /api и /media на backend.

Проверки frontend:

```sh
npm run build:client
npm run build:admin
npm run test:client
```

Для генерации TypeScript API типов backend должен быть запущен с development OpenAPI: `npm run gen:api`.

## Production через Docker Compose

См. подробную инструкцию в [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

Краткий запуск:

```sh
cp .env.production.example .env
# Отредактируйте .env: секрет, HTTPS origin/URL, часовой пояс и данные салона.
docker compose --env-file .env up -d --build
docker compose exec api python -m app.cli seed
docker compose exec api python -m app.cli create-admin
docker compose ps
```

Compose публикует Nginx на порту 8080 по умолчанию. Обязательно поставьте стек за доверенным HTTPS reverse proxy/load balancer и не публикуйте HTTP-порт напрямую в интернет. Не удаляйте volume `aquaspa_data`: в нём база и пользовательские медиа. Для обновления используйте `docker compose --env-file .env up -d --build`, для остановки без удаления данных — `docker compose down`.

## Конфигурация

- Корневой `.env` — backend и Docker Compose.
- `frontend-client/.env` — локальная настройка Vite React.
- `frontend-admin/.env` — локальная настройка Vite Vue.
- `.env.production.example` — шаблон окружения production (скопировать в неотслеживаемый `.env`).

В production задайте случайный SECRET_KEY 32+ символов, HTTPS PUBLIC_ORIGIN и PUBLIC_WEB_URL, точную CORS allowlist, Secure cookies и корректную IANA timezone. Не храните секреты в git.

## Структура

```text
.
├── backend/
│   ├── app/
│   ├── alembic/
│   ├── tests/
│   ├── Dockerfile
│   ├── docker-entrypoint.sh
│   └── requirements.lock
├── frontend-client/
├── frontend-admin/
├── packages/design-tokens/
├── docker/
│   ├── frontend.Dockerfile
│   └── nginx.conf
├── docs/DEPLOYMENT.md
├── .github/workflows/client-check.yml
├── docker-compose.yml
├── package.json
└── .env.production.example
```

## Важные ограничения

SQLite рассчитан на один API instance с умеренной конкуренцией записи. Не масштабируйте несколько API контейнеров на общий SQLite volume. Для высокой нагрузки и нескольких реплик потребуется осознанная миграция на PostgreSQL и пересмотр SQLite-специфичных транзакций. Compose-конфигурация — односерверная отправная точка, а не HA-платформа.

Список операционных мер, резервное копирование и восстановление описаны в [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). Перед публичным запуском выполните checklist безопасности и протестируйте восстановление резервной копии.
