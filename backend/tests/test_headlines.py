"""
概览 / Overview
---------------
头版选择测试 HL1–HL4（与前端 L15–L18 相同规则）。/ Headline tests HL1–HL4, same rules as frontend L15–L18.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.services.headlines import pick_headlines

NOW = datetime(2026, 12, 2, 19, 0, tzinfo=UTC)
AI, SPORTS, FINANCE, GITHUB = (uuid.uuid4() for _ in range(4))
DOMAIN_ORDER = [AI, GITHUB, FINANCE, SPORTS]


@dataclass
class Candidate:
    id: str
    domain_id: uuid.UUID
    importance_score: int
    content_type: str = "news"
    published_at: datetime = NOW - timedelta(hours=7)


def ids(items: list[Candidate]) -> list[str]:
    """取 id / Map to ids."""
    return [item.id for item in items]


def test_highest_score_per_domain_in_domain_order() -> None:
    """HL1"""
    items = [Candidate("sports-low", SPORTS, 3), Candidate("ai-low", AI, 5), Candidate("sports-high", SPORTS, 9), Candidate("ai-high", AI, 8)]
    assert ids(pick_headlines(items, NOW, DOMAIN_ORDER)) == ["ai-high", "sports-high"]


def test_domains_without_content_are_skipped() -> None:
    """HL2"""
    assert ids(pick_headlines([Candidate("finance", FINANCE, 4)], NOW, DOMAIN_ORDER)) == ["finance"]


def test_ties_go_to_the_newer_item() -> None:
    """HL3"""
    items = [
        Candidate("older", GITHUB, 7, published_at=NOW - timedelta(hours=10)),
        Candidate("newer", GITHUB, 7, published_at=NOW - timedelta(hours=4)),
    ]
    assert ids(pick_headlines(items, NOW, DOMAIN_ORDER)) == ["newer"]


def test_only_fresh_news_counts_and_empty_input() -> None:
    """HL4"""
    items = [
        Candidate("stale-news", AI, 10, published_at=NOW - timedelta(hours=30)),
        Candidate("curated", AI, 10, content_type="curated"),
        Candidate("people", AI, 10, content_type="people"),
        Candidate("fresh-news", AI, 1),
    ]
    assert ids(pick_headlines(items, NOW, DOMAIN_ORDER)) == ["fresh-news"]
    assert pick_headlines([], NOW, DOMAIN_ORDER) == []
