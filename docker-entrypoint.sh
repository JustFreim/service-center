#!/bin/sh
set -e
echo "Применяем миграции"
alembic upgrade head
echo "Заполняем базу демонстрационными данными, если она пустая"
python -m app.seed
echo "Запускаем сервер"
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
