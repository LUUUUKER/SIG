"""
概览 / Overview
---------------
头版选择（与前端 lib/headlines.ts 规则一致）：只看最近 24 小时的新闻；按领域顺序，每个领域取最重要的一条；
同分取较新；没有合格内容的领域跳过，绝不补内容。
Headline selection (same rules as the frontend lib/headlines.ts): news inside 24h only; one item per
domain in domain order; ties go to the newer item; domains without content are skipped.

包含 / Contents
- HeadlineCandidate：参与选择所需的最少属性（Protocol，ORM 文章与测试对象都满足）。
- pick_headlines(articles, now, domain_order)：返回头版列表。/ returns the headlines.
"""

import uuid
from collections.abc import Sequence
from datetime import datetime
from typing import Protocol, TypeVar

from app.services.freshness import is_within_24h


class HeadlineCandidate(Protocol):
    domain_id: uuid.UUID
    content_type: str
    published_at: datetime
    importance_score: int


Candidate = TypeVar("Candidate", bound=HeadlineCandidate)


def _is_better(candidate: HeadlineCandidate, current_best: HeadlineCandidate) -> bool:
    """分数高者胜；同分时发布较新者胜 / Higher score wins; ties go to the newer item."""
    if candidate.importance_score != current_best.importance_score:
        return candidate.importance_score > current_best.importance_score
    return candidate.published_at > current_best.published_at


def pick_headlines(
    articles: Sequence[Candidate], now: datetime, domain_order: Sequence[uuid.UUID]
) -> list[Candidate]:
    """
    选择头版 / Pick headlines.
    输入 / Input: articles（候选）、now、domain_order（启用领域的显示顺序）。
    输出 / Output: 每个有合格新闻的领域一条，按 domain_order 排列。/ one per domain with news, in order.
    算法 / Algorithm: 先过滤，再一次遍历记录每个领域的最佳候选，O(条数 + 领域数)。
                      Filter, then one pass keeping the best candidate per domain.
    步骤 / Steps
    1. 只保留类型为 news 且在 24 小时内的文章。/ Keep news inside 24h.
    2. 遍历，按 domain_id 记录最佳的一条。/ Track the best item per domain.
    3. 按领域顺序输出存在的那些。/ Emit in domain order, skipping missing domains.
    """
    best_by_domain: dict[uuid.UUID, Candidate] = {}
    for article in articles:
        if article.content_type != "news" or not is_within_24h(article.published_at, now):  # 步骤 1
            continue
        current_best = best_by_domain.get(article.domain_id)  # 步骤 2 / Step 2
        if current_best is None or _is_better(article, current_best):
            best_by_domain[article.domain_id] = article
    return [best_by_domain[domain_id] for domain_id in domain_order if domain_id in best_by_domain]  # 步骤 3
