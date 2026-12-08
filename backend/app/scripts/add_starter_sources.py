"""
概览 / Overview
---------------
命令行：往开发库添加一批推荐的 RSS 信息源（14 个，2026-12-06 逐个确认能访问）。已有的不重复添加、不覆盖你的修改；
对应领域已归档或不存在的跳过。添加后可在管理页随意修改或删除。
CLI: add 14 recommended RSS sources (each checked reachable on 2026-12-06). Existing ones are left alone;
sources whose domain is archived or missing are skipped. Edit or delete them freely afterwards.

用法 / Usage
    uv run python -m app.scripts.add_starter_sources

包含 / Contents
- StarterSource、STARTER_SOURCES：推荐清单；domain_slug 为 None 表示 general。/ the list; None = general.
- StarterSummary：新增与跳过（带原因）的名称。/ added and skipped names.
- add_starter_sources(session)：添加。/ add them.
- main()：连接开发库、添加、打印。/ connect, add, print.
"""

from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ConflictError
from app.db.session import make_engine, make_session_factory
from app.repositories import domains as domains_repo
from app.schemas.source import SourceCreate
from app.services.sources import create_source


@dataclass(frozen=True)
class StarterSource:
    """推荐信息源 / A recommended source."""

    name: str
    url: str
    domain_slug: str | None


STARTER_SOURCES: tuple[StarterSource, ...] = (
    StarterSource("OpenAI News", "https://openai.com/news/rss.xml", "ai"),
    StarterSource("Hugging Face Blog", "https://huggingface.co/blog/feed.xml", "ai"),
    StarterSource("Simon Willison", "https://simonwillison.net/atom/everything/", "ai"),
    StarterSource("Ars Technica", "https://feeds.arstechnica.com/arstechnica/index", "tech"),
    StarterSource("The Verge", "https://www.theverge.com/rss/index.xml", "tech"),
    StarterSource("GitHub Blog", "https://github.blog/feed/", "github"),
    StarterSource("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html", "finance"),
    StarterSource("SCMP China", "https://www.scmp.com/rss/4/feed", "us-china"),
    StarterSource("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml", "us-china"),
    StarterSource("ESPN", "https://www.espn.com/espn/rss/news", "sports"),
    StarterSource("ESPN NBA", "https://www.espn.com/espn/rss/nba/news", "sports"),
    StarterSource("Variety", "https://variety.com/feed/", "film"),
    StarterSource("IndieWire", "https://www.indiewire.com/feed/", "film"),
    StarterSource("Hacker News", "https://news.ycombinator.com/rss", None),
)


@dataclass
class StarterSummary:
    """添加结果 / What happened."""

    added: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)


def add_starter_sources(session: Session) -> StarterSummary:
    """
    添加推荐信息源 / Add the recommended sources.
    输出 / Output: StarterSummary；skipped 形如"CNBC（已存在）"。
    步骤 / Steps
    1. 取启用中的领域。/ Load active domains.
    2. 对应领域不可用 → 跳过。/ Skip when the domain is unavailable.
    3. 走与管理页相同的 create_source（同样的校验，逐个提交）；网址已存在 → 跳过。
       Create through the same service as the management page; skip existing URLs.
    """
    domain_ids_by_slug = {domain.slug: domain.id for domain in domains_repo.list_active(session)}  # 步骤 1
    summary = StarterSummary()
    for starter in STARTER_SOURCES:
        is_general = starter.domain_slug is None
        if not is_general and starter.domain_slug not in domain_ids_by_slug:  # 步骤 2 / Step 2
            summary.skipped.append(f"{starter.name}（领域已归档或不存在）")
            continue
        payload = SourceCreate.model_validate(
            {
                "name": starter.name,
                "url": starter.url,
                "kind": "rss",
                "isGeneral": is_general,
                "domainIds": [] if is_general else [domain_ids_by_slug[starter.domain_slug]],
            }
        )
        try:
            create_source(session, payload)  # 步骤 3 / Step 3
            summary.added.append(starter.name)
        except ConflictError:
            summary.skipped.append(f"{starter.name}（已存在）")
    return summary


def main() -> None:
    """入口 / Entry point. 步骤 / Steps: 1. 连接开发库。2. 添加。3. 打印结果。"""
    engine = make_engine(get_settings().database_url)  # 步骤 1 / Step 1
    with make_session_factory(engine)() as session:
        summary = add_starter_sources(session)  # 步骤 2 / Step 2
    engine.dispose()
    print(f"新增 {len(summary.added)} 个：{'、'.join(summary.added) or '无'}")  # 步骤 3 / Step 3
    if summary.skipped:
        print(f"跳过 {len(summary.skipped)} 个：{'、'.join(summary.skipped)}")


if __name__ == "__main__":
    main()
