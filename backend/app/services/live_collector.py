"""
概览 / Overview
---------------
真实采集器（阶段 4b-2）：真实模式下网页"更新"按钮调用它——抓取全部启用的 RSS 源（4a）→ AI 筛选与撰写（4b-1）→
返回本次新发布的文章数。抓取和处理都是每个源 / 每一条单独提交，所以中途出错时已完成的部分保留。
模型服务出错（例如额度用完）时流水线会停下：已发布的保留，没处理的下次继续；这里把它变成 PipelineStoppedError，
让这次更新记录为"失败"并写明原因与已发布篇数，用户能及时发现问题。
The live collector behind the refresh button in live mode: fetch every enabled RSS source, run the AI
pipeline, and return how many articles were published. Work is committed per source and per item, so
partial progress survives errors. A model service error stops the pipeline; it becomes
PipelineStoppedError so the run is marked failed with the reason and the number already published.

包含 / Contents
- PipelineStoppedError(message)：流水线因模型服务出错而停下。/ the pipeline stopped on a service error.
- ClientFactory：返回可用 with 的 httpx.Client 的工厂（测试注入假网络）。/ client factory, injectable.
- LiveCollector(filter_provider, writer_provider, min_importance, client_factory=make_client)：collect(session, now)。
"""

from collections.abc import Callable
from datetime import datetime

import httpx
from sqlalchemy.orm import Session

from app.llm.provider import LLMProvider
from app.pipeline.feed_client import make_client
from app.services.fetching import fetch_all
from app.services.news_pipeline import run_pipeline

ClientFactory = Callable[[], httpx.Client]


class PipelineStoppedError(Exception):
    """
    流水线因模型服务出错而停下 / The pipeline stopped on a model service error.
    属性 / Attributes: message —— 中文说明（原因 + 已发布篇数），会写进更新记录、显示在页眉。/ shown in the header.
    """

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class LiveCollector:
    """
    真实采集器 / Live collector.
    输入 / Input: filter_provider（筛选模型）、writer_provider（撰写模型）、min_importance（筛选门槛）、
                  client_factory（创建下载用的 httpx.Client；默认 make_client）。
    """

    def __init__(
        self,
        filter_provider: LLMProvider,
        writer_provider: LLMProvider,
        min_importance: int,
        client_factory: ClientFactory = make_client,
    ) -> None:
        self.filter_provider = filter_provider
        self.writer_provider = writer_provider
        self.min_importance = min_importance
        self.client_factory = client_factory

    def collect(self, session: Session, now: datetime) -> int:
        """
        采集一次 / Collect once.
        输入 / Input: session（抓取与流水线各自逐条提交）、now。
        输出 / Output: 本次新发布的文章数。/ number of articles published.
        异常 / Raises: PipelineStoppedError——模型服务出错使流水线停下（已发布的保留）。/ stopped on a service error.
        步骤 / Steps
        1. 抓取全部启用的 RSS 源（单个源失败只记在该源上，不中断）。/ Fetch every enabled RSS source.
        2. 处理全部待处理条目（不限条数，正式写入）。/ Process all pending items for real.
        3. 流水线停下 → PipelineStoppedError（原因 + 已发布篇数）；否则返回发布篇数。
           Stopped → raise with the reason and the count; otherwise return the count.
        """
        with self.client_factory() as client:
            fetch_all(session, now, client)  # 步骤 1 / Step 1
            summary = run_pipeline(  # 步骤 2 / Step 2
                session,
                now,
                filter_provider=self.filter_provider,
                writer_provider=self.writer_provider,
                client=client,
                min_importance=self.min_importance,
            )
        published_count = summary.count("published")  # 步骤 3 / Step 3
        if summary.stopped_reason is not None:
            raise PipelineStoppedError(f"{summary.stopped_reason}；已发布 {published_count} 篇，其余下次继续")
        return published_count
