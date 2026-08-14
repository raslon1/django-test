# Blog Backend (Django + Django Ninja)

Бэкенд для блог-платформы с аутентификацией по собственным токенам, CRUD для статей и
комментариев, PostgreSQL через Docker, структурированным логированием и набором
тестов на unittest/pytest.

## Технологии

- **Python** 3.10+ (3.14 через `.python-version`)
- **uv** — менеджер зависимостей/окружений (lockfile: `uv.lock`)
- **Django** 5.1 + **Django Ninja** 1.4 (+ `django-ninja-jwt` как бонус)
- **PostgreSQL** 16 (через `docker-compose`)
- **Аутентификация**: собственная модель `AuthToken` — 256 случайных буквенно-цифровых символов
- **Логирование**: `logging` из стандартной библиотеки с ротацией файлов + консольными обработчиками
- **Тесты**: `pytest-django` (также поддерживается стандартный `unittest.TestCase` Django)

## Структура проекта

```
test_django/
├── apps/
│   ├── users/        # пользователь, AuthToken, эндпоинты /auth
│   ├── articles/     # Article, Category, эндпоинты /articles
│   └── comments/     # Comment, эндпоинты /articles/{id}/comments
├── blog_backend/     # проект Django (settings, urls, wsgi/asgi)
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── manage.py
├── .env.example
└── .github/workflows/ci.yml
```

## Быстрый старт (Docker)

```bash
cp .env.example .env
docker compose up --build
# контейнер web применит миграции и запустит gunicorn на :8000 (зависимости ставятся через uv)
```

Документация OpenAPI: <http://localhost:8000/api/docs>

## Локальная разработка (uv)

```bash
# Установка всех зависимостей (включая dev-допы) в .venv — uv управляет и интерпретатором
uv sync --extra dev

# Для локальной разработки можно использовать SQLite, если нет Postgres
#   Windows PowerShell:  $env:USE_SQLITE=1
#   Linux/macOS:         export USE_SQLITE=1

uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

Всё запускается через `uv run`, поэтому активировать виртуальное окружение не нужно.

## Запуск тестов

```bash
uv run pytest              # весь набор
uv run pytest apps/users   # одно приложение
uv run pytest -k register  # фильтр по имени
uv run pytest --cov=apps   # покрытие
```

## Модель аутентификации

- `POST /api/auth/register` → возвращает `{ "token": "..." }` (256 буквенно-цифровых символов)
- `POST /api/auth/login`    → возвращает `{ "token": "..." }`
- `POST /api/auth/logout`   → инвалидирует текущий токен
- `GET  /api/auth/me`       → текущий пользователь

Все эндпоинты, требующие аутентификации, принимают токен одним из способов:

- заголовок `Authorization: Bearer <token>`,
- query-параметр `?token=<token>` или
- JSON в теле запроса `{"token": "<token>"}`.

Бонус от `django-ninja-jwt`:

- `POST /api/auth/jwt`          → `{ "access": "...", "refresh": "..." }`
- `POST /api/auth/jwt/refresh`  → `{ "access": "..." }`

## Логирование

Логи пишутся в `logs/app.log` (с ротацией) и в stdout. Каждый запрос связывается
с `request_id`. События аутентификации, CRUD-операции и ответы с кодом 5xx
логируются с уровнями `INFO` / `WARNING` / `ERROR`.

## Админка

`/admin/` — управление пользователями, статьями, категориями и комментариями.
Создайте суперпользователя командой `uv run python manage.py createsuperuser`.

## CI/CD

В `.github/workflows/ci.yml` предоставлен минимальный GitHub Actions workflow,
который запускает `ruff` + `pytest` при каждом пуше.
