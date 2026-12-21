# Работа с Git

Модель веток простая. В `main` лежит стабильная версия, в `develop` собирается текущая работа, каждая функция делается в своей ветке `feature/...` и сливается в `develop` через merge commit.

## Быстрый старт

Репозиторий с готовой историей создаёт скрипт:

```bash
bash tools/init_git.sh
```

Скрипт делает коммиты по логическим блокам, создаёт ветки и сливает их. Если вы хотите вести историю вручную, команды ниже.

```bash
git init -b main
git add . && git commit -m "chore: каркас проекта"
git checkout -b develop
git checkout -b feature/orders-api
# работа и коммиты
git checkout develop && git merge --no-ff feature/orders-api
git checkout main && git merge --no-ff develop
```

## Публикация на GitHub

Создайте пустой репозиторий на github.com без README, затем:

```bash
git remote add origin https://github.com/<логин>/<репозиторий>.git
git push -u origin --all
```

После первого push во вкладке Actions запустится pipeline из `.github/workflows/ci.yml`.

## Правила коммитов

Сообщение начинается с типа: `feat`, `fix`, `test`, `docs`, `chore`, `ci`. Пример: `feat: расчёт скидки при сумме больше порога`. В `main` и `develop` код попадает только после зелёного CI.
