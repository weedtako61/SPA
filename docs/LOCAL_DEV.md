# Локальный запуск AQUASPA

Для запуска публичного сайта и админ-панели на одном origin используется одна команда из корня репозитория:

```powershell
npm ci
npm run dev:client
```

Команда поднимает два Vite-процесса:
- публичный React-клиент слушает `127.0.0.1:5173`;
- Vue-админка слушает внутренний порт `127.0.0.1:5174`.

Vite-клиент проксирует `/admin` на внутренний сервер админки. Поэтому в браузере используется единый адрес:

```text
http://localhost:5173/admin/
```

Публичный сайт доступен по адресу `http://localhost:5173/`. Запускать отдельную команду `npm run dev:admin` одновременно с `npm run dev:client` не нужно: админка уже запускается скриптом `scripts/dev-stack.mjs`.

Backend запускается отдельно из активированного Python virtualenv:

```powershell
cd backend
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Остановить frontend-процессы можно сочетанием `Ctrl+C` в окне, где выполняется `npm run dev:client`.
