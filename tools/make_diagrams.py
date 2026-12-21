"""Строит docs/er-diagram.png из моделей SQLAlchemy и docs/use-case.png. Нужен graphviz (dot)."""

import subprocess
from pathlib import Path

from app import models  # noqa: F401
from app.database import Base

DOCS = Path(__file__).resolve().parent.parent / "docs"
FONT = "DejaVu Sans"


def render(name: str, source: str) -> None:
    (DOCS / f"{name}.dot").write_text(source, encoding="utf-8")
    subprocess.run(
        ["dot", "-Tpng", "-Gdpi=130", str(DOCS / f"{name}.dot"), "-o", str(DOCS / f"{name}.png")],
        check=True,
    )


def er() -> str:
    lines = [
        "digraph ER {",
        f'rankdir=LR; nodesep=0.5; ranksep=1.1; node [shape=plain, fontname="{FONT}", fontsize=10];',
        f'edge [color="#1D5FC4", fontname="{FONT}", fontsize=9, arrowtail=tee, dir=both, arrowhead=crow];',
    ]
    for table in Base.metadata.sorted_tables:
        rows = []
        for col in table.columns:
            mark = "PK" if col.primary_key else ("FK" if col.foreign_keys else "")
            extra = " NULL" if col.nullable and not col.primary_key else ""
            rows.append(
                f'<TR><TD ALIGN="LEFT" WIDTH="26"><B>{mark or "&nbsp;"}</B></TD>'
                f'<TD ALIGN="LEFT">{col.name}</TD><TD ALIGN="LEFT">{str(col.type)}{extra}</TD></TR>'
            )
        lines.append(
            f'{table.name} [label=<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" '
            f'CELLPADDING="4" COLOR="#1D5FC4"><TR><TD COLSPAN="3" BGCOLOR="#1D5FC4">'
            f'<FONT COLOR="white"><B>{table.name}</B></FONT></TD></TR>{"".join(rows)}</TABLE>>];'
        )
    for table in Base.metadata.sorted_tables:
        for col in table.columns:
            for fk in col.foreign_keys:
                lines.append(f'{fk.column.table.name} -> {table.name} [label="{col.name}"];')
    lines.append("}")
    return "\n".join(lines)


def use_case() -> str:
    cases = {
        "guest": ["Регистрация", "Вход в систему"],
        "user": [
            "Просмотр своих заявок",
            "Фильтр по диапазону суммы",
            "Просмотр карточки заявки",
            "Создание заявки",
            "Редактирование своей заявки",
            "Отчёт по своим заявкам",
        ],
        "admin": [
            "Просмотр всех заявок",
            "Смена статуса заявки",
            "Назначение мастера",
            "Удаление заявки",
            "Управление услугами",
            "Управление клиентами и мастерами",
            "Отчёт по всем заявкам",
        ],
    }
    out = [
        "digraph UC {",
        f'rankdir=LR; fontname="{FONT}"; nodesep=0.25; ranksep=1.6;',
        f'node [fontname="{FONT}", fontsize=10]; edge [fontname="{FONT}", fontsize=9];',
        'subgraph cluster_sys { label="Информационная система сервисного центра"; style="rounded";'
        ' color="#1D5FC4"; fontcolor="#10294A";',
        'node [shape=ellipse, style=filled, fillcolor="#E7F0FC", color="#1D5FC4"];',
    ]
    ids = {}
    for actor, names in cases.items():
        for i, name in enumerate(names):
            ids[name] = f"{actor}{i}"
            out.append(f'{ids[name]} [label="{name}"];')
    out.append('calc [label="Расчёт стоимости и скидки 6%"];')
    out.append("}")
    out += [
        'node [shape=box, style="filled", fillcolor="#10294A", fontcolor="white", color="#10294A"];',
        'guest [label="Гость"]; user [label="Пользователь"]; admin [label="Администратор"];',
    ]
    for actor, names in cases.items():
        for name in names:
            out.append(f"{actor} -> {ids[name]} [arrowhead=none];")
    out += [
        'admin -> user [arrowhead=empty, style=dashed, label="включает права"];',
        f'{ids["Создание заявки"]} -> calc [style=dashed, label="include"];',
        f'{ids["Редактирование своей заявки"]} -> calc [style=dashed, label="include"];',
        "{rank=same; guest; user; admin;}",
        "}",
    ]
    return "\n".join(out)


if __name__ == "__main__":
    render("er-diagram", er())
    render("use-case", use_case())
    print("Диаграммы обновлены")
