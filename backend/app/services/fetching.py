"""
概览 / Overview
---------------
抓取信息源（阶段 4a）：逐个下载启用的 RSS 源，挑出最近的条目存进 raw_items，并记录每个源的抓取结果。
每个源单独提交，一个源失败不影响其他。4a 只有命令行会调用它；4b 起接入"更新"。
Fetch sources: download each enabled RSS source, store its recent entries in raw_items and record the
outcome. Sources commit separately, so one failure never affects the rest. Only the CLI calls this in 4a;
4b connects it to refreshes.

包含 / Contents
- LOOKBACK（7 天）、MAX_ENTRIES_PER_SOURCE（20）：只处理最近的条目。/ limits on what is kept.
  新闻只展示 24 小时，但精选文章可以回看 7 天，所以先都存下来，4b 再区分。
- FetchOutcome：一个源的结果。/ one source's outcome.
- select_recent(entries, now)：挑出最近的条目。/ pick recent entries.
- fetch_source(session, source, now, client)：抓取一个源。/ fetch one source.
- fetch_all(session, now, client)：抓取全部启用的 RSS 源。/ fetch every enabled RSS source.
"""

import logging
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

import httpx
from sqlalchemy.orm import Session

from app.models import Source
from app.pipeline.feed_client import FeedError, download
from app.pipeline.feed_parser import FeedEntry, parse_feed
from app.repositories import raw_items as raw_items_repo
from app.repositories import sources as sources_repo
from app.services.freshness import FUTURE_TOLERANCE

logger = logging.getLogger(__name__)

LOOKBACK = timedelta(days=7)
MAX_ENTRIES_PER_SOURCE = 20
UNEXPECTED_ERROR_MESSAGE = "处理时出错，详见后端日志"


@dataclass(frozen=True)
class FetchOutcome:
    """
    一个源的抓取结果 / One source's outcome.
    字段 / Fields: recent_count —— 最近 7 天内的条数；added_count —— 其中新增的；error —— 失败原因，成功为 None。
    """

    source_name: str
    recent_count: int = 0
    added_count: int = 0
    error: str | None = None


def select_recent(entries: Sequence[FeedEntry], now: datetime) -> list[FeedEntry]:
    """
    挑出最近的条目 / Pick recent entries.
    输入 / Input: entries、now。
    输出 / Output: 最近 7 天内、最多 20 条、最新在前，published_at 均已补齐。/ newest first, times filled in.
    步骤 / Steps
    1. 没有发布时间的按抓取时间算。/ Missing times become now.
    2. 去掉超过 7 天的，以及比现在晚 5 分钟以上的（时间到了下次再抓）。/ Drop old and future entries.
    3. 按时间倒序取前 20 条。/ Newest 20.
    """
    dated = [entry if entry.published_at is not None else replace(entry, published_at=now) for entry in entries]  # 步骤 1

    def published(entry: FeedEntry) -> datetime:
        return entry.published_at or now

    in_window = [entry for entry in dated if now - LOOKBACK <= published(entry) <= now + FUTURE_TOLERANCE]  # 步骤 2
    return sorted(in_window, key=published, reverse=True)[:MAX_ENTRIES_PER_SOURCE]  # 步骤 3 / Step 3


def fetch_source(session: Session, source: Source, now: datetime, client: httpx.Client) -> FetchOutcome:
    """
    抓取一个源 / Fetch one source.
    输入 / Input: session、source、now、client。
    输出 / Output: FetchOutcome；失败不抛异常，原因写进结果与信息源。/ never raises for feed failures.
    步骤 / Steps
    1. 下载并解析。/ Download and parse.
    2. 挑出最近的，存进 raw_items（已有的跳过）。/ Store recent entries, skipping known ones.
    3. 下载或解析失败：记下原因。/ Record a download or parse failure.
    4. 更新信息源的"上次抓取"并提交。/ Update the source's fetch status and commit.
    """
    try:
        entries = parse_feed(download(client, source.url))  # 步骤 1 / Step 1
        recent = select_recent(entries, now)  # 步骤 2 / Step 2
        added_count = raw_items_repo.insert_new(session, source, recent, now)
        outcome = FetchOutcome(source.name, recent_count=len(recent), added_count=added_count)
    except FeedError as error:  # 步骤 3 / Step 3
        outcome = FetchOutcome(source.name, error=error.message)
    _record_outcome(session, source, outcome, now)  # 步骤 4 / Step 4
    return outcome


def _record_outcome(session: Session, source: Source, outcome: FetchOutcome, now: datetime) -> None:
    """写"上次抓取"并提交 / Write the fetch status and commit."""
    source.last_fetched_at = now
    source.last_fetch_status = "ok" if outcome.error is None else "failed"
    source.last_fetch_error = outcome.error
    session.commit()


def fetch_all(session: Session, now: datetime, client: httpx.Client) -> list[FetchOutcome]:
    """
    抓取全部启用的 RSS 源 / Fetch every enabled RSS source.
    输出 / Output: 每个源一个结果，按名称排序。/ one outcome per source, by name.
    步骤 / Steps
    1. 取启用且类型为 rss 的源；只记 ID，轮到时再读取（抓取期间可能被用户删除，已删除的跳过）。
       List ids of enabled RSS sources; reload each in turn, skipping any deleted meanwhile.
    2. 逐个抓取。/ Fetch each one.
    3. 意料之外的错误：记日志、回滚这个源写到一半的内容、标为失败，继续下一个。
       Unexpected error: log, roll back this source's partial work, mark it failed, continue.
    """
    outcomes: list[FetchOutcome] = []
    source_ids = [source.id for source in sources_repo.list_fetchable(session)]  # 步骤 1 / Step 1
    for source_id in source_ids:
        source = sources_repo.get(session, source_id)
        if source is None:
            continue
        source_name = source.name
        try:
            outcomes.append(fetch_source(session, source, now, client))  # 步骤 2 / Step 2
        except Exception:  # 步骤 3 / Step 3
            logger.exception("抓取「%s」时出错 / failed to fetch a source", source_name)
            session.rollback()
            outcome = FetchOutcome(source_name, error=UNEXPECTED_ERROR_MESSAGE)
            source = sources_repo.get(session, source_id)
            if source is not None:
                _record_outcome(session, source, outcome, now)
            outcomes.append(outcome)
    return outcomes
