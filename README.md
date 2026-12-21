# Сервисный центр

Информационная система для учёта заявок на ремонт оборудования. Учебная практика, вариант по зачётке 09С4116, K = 4116.

## Запуск одной командой

```bash
docker compose up --build
```

Первый запуск занимает около минуты: поднимается PostgreSQL, применяются миграции и создаётся 41 160 демонстрационных заявок. Затем откройте http://localhost:8000.

Документация API с возможностью пробовать запросы: http://localhost:8000/docs.

Демонстрационные аккаунты.

| Роль | Почта | Пароль |
|---|---|---|
| Администратор | admin@service.local | Admin123! |
| Пользователь | user@service.local | User123! |

Остановить: `docker compose down`. Остановить и стереть данные: `docker compose down -v`.

## Параметры варианта

| Параметр | Значение |
|---|---|
| Предметная область | сервисный центр |
| Скидка | 6 процентов при сумме больше 411 600 ₽ |
| Период отчёта | 4116 дней |
| Фильтр по сумме | от 205 800 до 617 400 ₽ |
| Цветовая схема | синяя |
| Права пользователя | создаёт и редактирует свои заявки |
| Сиды | 41 160 заявок |

Все числа считаются в `app/business.py` из одного значения K.

## Экраны

Вход и регистрация, список заявок с пагинацией и фильтром, карточка заявки, форма создания и редактирования, отчёт за период.

## Разработка без Docker

Нужны Python 3.12 и PostgreSQL.

```bash
python -m venv .venv
source .venv/bin/activate            # в Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
export DATABASE_URL=postgresql+psycopg2://service:service@localhost:5432/service
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload
```

## Тесты и линтер

```bash
ruff check . && ruff format --check .
pytest
```

По умолчанию тесты используют временную SQLite, чтобы не трогать рабочую базу. Чтобы прогнать их на PostgreSQL, задайте отдельную базу:

```bash
export TEST_DATABASE_URL=postgresql+psycopg2://service:service@localhost:5432/service_test
pytest
```

Порог покрытия 60 процентов проверяется автоматически, сейчас около 99.

## Структура

```
app/            backend: модели, схемы, маршруты, сиды
app/static/     frontend: index.html, styles.css, app.js
alembic/        миграции
tests/          модульные и интеграционные тесты
docs/           ТЗ, диаграммы, инструкция по Git
tools/          генератор диаграмм и скрипт создания репозитория
.github/        pipeline CI
```

Подробности в `docs/TZ.md`, работа с ветками в `docs/GIT.md`.
