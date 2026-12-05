"""存量新品项目挂载到父级（两级结构迁移）。

规则：名称含「-」或「_」时取前半段，若存在同名顶级项目，则挂为其子级。
只处理 parent_id 为空的记录，可重复执行。

用法（先看计划，再执行）：
    cd /home/ubuntu/apps/qiyuan_sys_erp/backend
    .venv/bin/python -m app.scripts.migrate_project_tree            # dry-run
    .venv/bin/python -m app.scripts.migrate_project_tree --apply    # 真正写入
"""

from __future__ import annotations

import sys

from app.db.session import SessionLocal
from app.models.new_product import (
    PROJECT_LEVEL_CHILD,
    PROJECT_LEVEL_ROOT,
    NewProductProject,
)

SEPARATORS = ("-", "－", "_", "—")


def split_prefix(name: str) -> str | None:
    """取名称的前半段：'硅胶盘-双耳结构' → '硅胶盘'。"""
    text = name.strip()
    positions = [text.index(s) for s in SEPARATORS if s in text]
    if not positions:
        return None
    prefix = text[: min(positions)].strip()
    return prefix or None


def main() -> int:
    apply = "--apply" in sys.argv
    db = SessionLocal()
    try:
        roots = (
            db.query(NewProductProject)
            .filter(NewProductProject.parent_id.is_(None))
            .all()
        )
        by_name = {}
        for project in roots:
            by_name.setdefault(project.name.strip(), project)

        plan: list[tuple[NewProductProject, NewProductProject]] = []
        skipped: list[tuple[str, str]] = []
        for project in roots:
            prefix = split_prefix(project.name)
            if not prefix:
                continue
            parent = by_name.get(prefix)
            if parent is None:
                skipped.append((project.name, f"没有名为「{prefix}」的顶级项目"))
                continue
            if parent.id == project.id:
                continue
            plan.append((project, parent))

        print(f"[tree] 待挂载 {len(plan)} 条，无法匹配 {len(skipped)} 条")
        for child, parent in plan:
            print(f"  {child.name}  →  {parent.name} (id={parent.id})")
        for name, reason in skipped:
            print(f"  [跳过] {name}：{reason}")

        if not apply:
            print("[tree] dry-run 结束，确认无误后加 --apply 执行")
            return 0

        for child, parent in plan:
            child.parent_id = parent.id
            child.level = PROJECT_LEVEL_CHILD
            # 父级不承载形态类型，子级默认按结构形态归类，后续可在页面上改
            child.sub_type = child.sub_type or "form"
        for project in roots:
            if project.parent_id is None:
                project.level = PROJECT_LEVEL_ROOT
        db.commit()
        print(f"[tree] 已挂载 {len(plan)} 条子级")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
