"""
概览 / Overview
---------------
命令行：清理演示数据（阶段 4b-2，切到真实模式时用）。默认只预览要删除的内容；加 --apply 才真正删除，并且要求
.env 里已设 NEWS_MODE=live（演示模式下删了，更新按钮又会造出演示文章）。已收藏的演示文章保留。重复运行没有副作用。
CLI: clear demo data when switching to live mode. Preview by default; --apply deletes and requires
NEWS_MODE=live. Saved demo articles stay. Safe to run repeatedly.

用法 / Usage
    uv run python -m app.scripts.clear_demo            # 预览 / preview
    uv run python -m app.scripts.clear_demo --apply    # 删除（需 NEWS_MODE=live）/ delete

包含 / Contents
- NOTHING_TO_CLEAR_MESSAGE、APPLY_NEEDS_LIVE_MESSAGE：提示文字。/ messages.
- format_plan(plan, applied)：把计划排成文本。/ render the plan.
- main(argv=None)：返回退出码（演示模式下 --apply 为 1）。/ exit code.
"""

import argparse
import sys

from app.core.config import get_settings
from app.db.session import make_engine, make_session_factory
from app.demo.cleanup import ClearDemoPlan, apply_clear_demo, plan_clear_demo

NOTHING_TO_CLEAR_MESSAGE = "没有需要清理的演示数据。"
APPLY_NEEDS_LIVE_MESSAGE = "请先在仓库根目录 .env 中设置 NEWS_MODE=live，再加 --apply 清理（演示模式下删了，更新按钮又会生成演示文章）。"


def format_plan(plan: ClearDemoPlan, applied: bool) -> str:
    """
    排版计划 / Render the plan.
    输出 / Output: 没有可删的 → NOTHING_TO_CLEAR_MESSAGE（若有保留的已收藏文章再加一行）；否则第一行为"将删除"（预览）或
                   "已删除"，后面是各项数量与演示信息源名称；预览时最后提示加 --apply。
    """
    kept_line = f"保留已收藏的演示文章 {plan.kept_saved_count} 篇（只在收藏夹中显示）"
    if plan.is_empty:
        return NOTHING_TO_CLEAR_MESSAGE + (f"\n{kept_line}" if plan.kept_saved_count else "")
    lines = [
        "已删除：" if applied else "将删除：",
        f"- 未收藏的演示文章 {len(plan.article_ids)} 篇（连同原文链接与深度分析）",
        f"- 不再使用的事件聚类 {len(plan.cluster_ids)} 个",
        f"- 演示信息源 {len(plan.source_ids)} 个" + (f"：{'、'.join(plan.source_names)}" if plan.source_names else ""),
        kept_line,
    ]
    if not applied:
        lines.append("确认后加 --apply 执行。")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    """
    入口 / Entry point.
    输出 / Output: 退出码——演示模式下要求 --apply 为 1，其余为 0。/ 1 when --apply is refused, else 0.
    步骤 / Steps
    1. 解析 --apply；演示模式下要求删除 → 打印说明并返回 1。/ Refuse --apply in demo mode.
    2. 连接开发库，在一个事务中算出计划；--apply 时按计划删除并提交。/ Plan, and apply in one transaction.
    3. 打印计划或结果。/ Print.
    """
    parser = argparse.ArgumentParser(description="清理演示数据 / Clear demo data")
    parser.add_argument("--apply", action="store_true", help="真正删除（需要 NEWS_MODE=live）/ delete for real")
    args = parser.parse_args(argv)  # 步骤 1 / Step 1
    settings = get_settings()
    if args.apply and settings.news_mode != "live":
        print(APPLY_NEEDS_LIVE_MESSAGE)
        return 1
    engine = make_engine(settings.database_url)  # 步骤 2 / Step 2
    with make_session_factory(engine).begin() as session:
        plan = plan_clear_demo(session)
        if args.apply:
            apply_clear_demo(session, plan)
    engine.dispose()
    print(format_plan(plan, applied=args.apply))  # 步骤 3 / Step 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
