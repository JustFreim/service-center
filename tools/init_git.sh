#!/usr/bin/env bash
# Создаёт репозиторий с ветками main, develop и feature/*, коммитит файлы логическими блоками.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ -d .git ]; then echo "Репозиторий уже создан"; exit 1; fi

git init -b main >/dev/null
commit() { git add -- "${@:2}"; git commit -q -m "$1"; }
feature() {
  local branch="$1" message="$2"; shift 2
  git checkout -q -b "$branch" develop
  commit "$message" "$@"
  git checkout -q develop
  git merge -q --no-ff "$branch" -m "Merge $branch into develop"
}

commit "chore: каркас проекта" .gitattributes .gitignore .env.example pyproject.toml requirements.txt requirements-dev.txt README.md
git checkout -q -b develop

feature feature/db-schema "feat: модели, бизнес-правила и миграция базы" \
  app/__init__.py app/config.py app/database.py app/models.py app/business.py alembic.ini alembic
feature feature/auth-and-roles "feat: JWT, роли admin и user, регистрация и вход" \
  app/security.py app/deps.py app/schemas.py app/routers/__init__.py app/routers/auth.py
feature feature/orders-api "feat: API заявок, клиентов, услуг и отчёта за период" \
  app/routers/orders.py app/routers/clients.py app/routers/catalog.py app/routers/reports.py app/main.py
feature feature/seeds "feat: сиды на 41160 заявок" app/seed.py
feature feature/frontend "feat: интерфейс в синей гамме, четыре экрана" app/static
feature feature/tests "test: 38 тестов, покрытие выше 60 процентов" tests
feature feature/docker-ci "ci: Docker, docker compose и GitHub Actions" \
  Dockerfile docker-entrypoint.sh docker-compose.yml .dockerignore .github
feature feature/docs "docs: ТЗ, диаграммы и инструкция по Git" docs tools

git checkout -q main
git merge -q --no-ff develop -m "Release 1.0: информационная система сервисного центра"
git status --short
echo "Готово. Ветки:"; git branch
