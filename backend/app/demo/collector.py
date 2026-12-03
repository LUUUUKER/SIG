"""
概览 / Overview
---------------
演示采集器：在阶段 4 的真实采集之前，代替"抓取 → 筛选 → 蒸馏 → 分类"整条流水线。每次调用新增 3 条演示文章
（ID 带随机标记，每次都是新内容），对应领域已归档时跳过那一条。
Demo collector standing in for the phase-4 pipeline. Each call adds three demo articles with fresh ids;
items whose domain is archived are skipped.

包含 / Contents
- DemoCollector(delay_seconds, sleep)：collect(session, now) → 新增条数。/ returns the number added.
"""

import time
import uuid
from collections.abc import Callable
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.demo.demo_content import build_refresh_articles
from app.demo.seed import write_demo_article
from app.models import Source
from app.repositories import domains as domains_repo


class DemoCollector:
    """
    演示采集器 / Demo collector.
    参数 / Args: delay_seconds —— 模拟耗时（0 表示不等待）；sleep —— 等待函数（测试可替换）。
    """

    def __init__(self, delay_seconds: float, sleep: Callable[[float], None] = time.sleep) -> None:
        self.delay_seconds = delay_seconds
        self.sleep = sleep

    def collect(self, session: Session, now: datetime) -> int:
        """
        采集 / Collect.
        输入 / Input: session（调用方负责提交或回滚）、now。
        输出 / Output: 本次新增的文章数。/ number of articles added.
        步骤 / Steps
        1. 模拟耗时。/ Simulate work.
        2. 取启用中的领域与全部信息源（用于关联原文链接）。/ Load active domains and sources.
        3. 生成本次的 3 条文章，领域不可用则跳过，其余写入。/ Write the batch, skipping unavailable domains.
        """
        if self.delay_seconds > 0:  # 步骤 1 / Step 1
            self.sleep(self.delay_seconds)
        domains_by_slug = {domain.slug: domain for domain in domains_repo.list_active(session)}  # 步骤 2
        sources_by_url = {source.url: source for source in session.scalars(select(Source))}

        added = 0
        for demo_article in build_refresh_articles(now, run_tag=uuid.uuid4().hex[:8]):  # 步骤 3 / Step 3
            domain = domains_by_slug.get(demo_article.domain_slug)
            if domain is None:
                continue
            write_demo_article(session, demo_article, domain, sources_by_url)
            added += 1
        session.flush()
        return added
