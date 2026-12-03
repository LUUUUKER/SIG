"""
概览 / Overview
---------------
演示内容（纯数据与纯函数，不碰数据库）：默认领域、演示信息源、演示文章。文章内容与前端 mockData.ts 一致，
时间按"当前时刻往前推 N 小时"生成，因此任何时候写入都能演示 24 小时窗口。每篇文章都是演示，不代表真实报道。
Demo content as pure data and functions (no database): default domains, demo sources and demo articles.
Articles match the frontend mockData.ts; timestamps are "now minus N hours" so the 24h window works
whenever they are written. Every article is a demo, not real reporting.

包含 / Contents
- DefaultDomain / DEFAULT_DOMAINS：7 个默认领域（slug、名称、导航符号、AI 分类说明）。
- DemoSource / DEMO_SOURCES：演示信息源（备注"演示示例"，阶段 4 前不会抓取）。
- DemoLink / DemoArticle：一篇演示文章及其原文链接。/ a demo article and its original link.
- CONTENT_TYPE_CODES：前端中文类型 → 数据库代码。/ frontend label → database code.
- demo_cluster_id(article_id)：由文章 ID 推出固定的事件聚类 ID（uuid5），使重复写入幂等。
- build_demo_articles(now)：生成全部演示文章。/ build every demo article.
- build_refresh_articles(now, run_tag)：一次模拟更新新增的 3 条文章（ID 带 run_tag，每次都不同）。
  The three articles one simulated refresh adds; ids carry run_tag so every run is new.
"""

import uuid
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

CONTENT_TYPE_CODES = {"新闻": "news", "精选文章": "curated", "名人动态": "people"}
DEMO_CLUSTER_NAMESPACE = uuid.UUID("5f1a3c2e-7a43-4c4e-9a5b-2d9b1c8e4f60")


@dataclass(frozen=True)
class DefaultDomain:
    slug: str
    name: str
    mark: str
    description: str
    sort_order: int


DEFAULT_DOMAINS: tuple[DefaultDomain, ...] = (
    DefaultDomain("ai", "AI", "✳", "人工智能模型、AI 产品与 Agent、研究进展、AI 公司与相关政策。", 10),
    DefaultDomain("tech", "科技", "⌘", "消费电子、软件与互联网产品、科技公司与产业动态（AI 与开源单列）。", 20),
    DefaultDomain("github", "GitHub", "⌥", "开源项目、重要版本发布、开发者工具与 GitHub 社区动态。", 30),
    DefaultDomain("finance", "金融", "↗", "宏观经济、市场、公司财报与投资，尤其关注科技公司的财务。", 40),
    DefaultDomain("us-china", "中美政治", "◎", "中美关系、科技与贸易政策、监管与地缘政治。", 50),
    DefaultDomain("sports", "体育", "◌", "篮球等体育赛事、球队与运动员动态、比赛与战术分析。", 60),
    DefaultDomain("film", "影视", "▤", "电影、剧集、流媒体、影展与影视行业动态。", 70),
)


@dataclass(frozen=True)
class DemoSource:
    name: str
    url: str
    kind: str
    is_general: bool
    domain_slugs: tuple[str, ...]
    notes: str = "演示示例：阶段 4 接入真实采集前不会抓取，可随时删除。"


DEMO_SOURCES: tuple[DemoSource, ...] = (
    DemoSource("Anthropic Engineering", "https://www.anthropic.com/engineering", "web", False, ("ai",)),
    DemoSource("Stanford HAI", "https://hai.stanford.edu/news", "web", False, ("ai",)),
    DemoSource("iFixit News", "https://www.ifixit.com/News", "web", False, ("tech",)),
    DemoSource("Open Source Guides", "https://opensource.guide/", "web", False, ("github",)),
    DemoSource("Investor.gov", "https://www.investor.gov/", "web", False, ("finance",)),
    DemoSource("Federal Register", "https://www.federalregister.gov/", "web", False, ("us-china",)),
    DemoSource("NBA Stats", "https://www.nba.com/stats", "web", False, ("sports",)),
    DemoSource("BFI", "https://www.bfi.org.uk/", "web", False, ("film",)),
)


@dataclass(frozen=True)
class DemoLink:
    url: str
    publisher: str
    title: str
    published_at: datetime
    source_url: str


@dataclass(frozen=True)
class DemoArticle:
    id: str
    domain_slug: str
    content_type: str
    title: str
    summary: str
    key_points: tuple[str, ...]
    published_at: datetime
    first_seen_at: datetime
    latest_development_at: datetime
    importance_score: int
    reading_minutes: int
    link: DemoLink


@dataclass(frozen=True)
class _ArticleSeed:
    id: str
    domain_slug: str
    type_label: str
    title: str
    summary: str
    key_points: tuple[str, ...]
    hours_ago: float
    importance_score: int
    reading_minutes: int
    publisher: str
    url: str
    source_url: str
    development_hours_ago: float | None = None


_DEMO_KEY_POINTS = (
    "这是演示内容，用于展示详情页的版式与层次。",
    "正式版会从原始资料提取重点，并核实发布时间与事件状态。",
    "事实、来源观点与 AI 推断会分开呈现。",
)

_AGENTS_URL = "https://www.anthropic.com/engineering/building-effective-agents"
_OPEN_SOURCE_URL = "https://opensource.guide/how-to-contribute/"

_NEWS_SEEDS: tuple[_ArticleSeed, ...] = (
    _ArticleSeed(
        "news-ai-agents", "ai", "新闻", "当 AI 开始替你行动，谁来决定它的边界？",
        "从回答问题到调用工具，Agent 的变化不只发生在模型能力上。权限、可追踪性与人的控制权，正在成为产品设计中更重要的问题。",
        (
            "这是一篇用于展示阅读体验的专题示例，而非当日新闻报道。",
            "以 Agent 为线索，讨论模型、工具与权限如何组成可用的系统。",
            "判断 Agent 产品要同时看能力、授权范围与出错后的恢复能力。",
        ),
        3, 9, 6, "研究阅读专题", _AGENTS_URL, "https://www.anthropic.com/engineering", development_hours_ago=1,
    ),
    _ArticleSeed(
        "news-ai-landing", "ai", "新闻", "从演示到落地，AI 产品还需要跨过哪些门槛？",
        "头版专题演示 · 从原始资料出发，梳理关键问题、不同观点与值得继续观察的变化。",
        _DEMO_KEY_POINTS, 11, 6, 5, "相关参考资料", _AGENTS_URL, "https://www.anthropic.com/engineering",
    ),
    _ArticleSeed(
        "news-tech-ecosystem", "tech", "新闻", "设备之外，生态如何影响我们的选择？",
        "连接性、可维修性与长期支持，让一次购买成为对整套使用体验的选择。",
        _DEMO_KEY_POINTS, 5, 7, 5, "专题阅读示例", "https://www.ifixit.com/News", "https://www.ifixit.com/News",
    ),
    _ArticleSeed(
        "news-github-stars", "github", "新闻", "一个开源项目，值得关注的不只是 Star 数",
        "从文档、维护节奏到真实使用场景：如何判断一个项目是否值得加入你的工具箱。",
        _DEMO_KEY_POINTS, 7, 8, 4, "GitHub Open Source Guides", _OPEN_SOURCE_URL, "https://opensource.guide/",
    ),
    _ArticleSeed(
        "news-github-stale", "github", "新闻", "开源协作如何把一个想法变成可靠的工具？",
        "演示用的过期条目：发布已超过 24 小时，不应出现在信息流中。",
        _DEMO_KEY_POINTS, 30, 10, 5, "相关参考资料", _OPEN_SOURCE_URL, "https://opensource.guide/",
    ),
    _ArticleSeed(
        "news-finance-capex", "finance", "新闻", "从算力到现金流：如何阅读科技公司的投入",
        "把资本支出、收入和实际需求放在一起，理解一家公司正在押注怎样的未来。",
        _DEMO_KEY_POINTS, 9, 7, 7, "SEC 投资者资料", "https://www.investor.gov/", "https://www.investor.gov/",
    ),
    _ArticleSeed(
        "news-policy-source", "us-china", "新闻", "阅读一项科技政策，从原文与实施范围开始",
        "区分政策提议、正式发布与实际生效，再比较不同利益相关方的解读。",
        _DEMO_KEY_POINTS, 12, 8, 6, "政策原始资料入口", "https://www.federalregister.gov/", "https://www.federalregister.gov/",
    ),
    _ArticleSeed(
        "news-sports-nba", "sports", "新闻", "看懂一场 NBA 比赛，比分之外还有什么？",
        "回合节奏、轮换方式和空间分布，往往比一张赛后数据表更能解释球队如何获胜。",
        _DEMO_KEY_POINTS, 14, 6, 5, "NBA Stats", "https://www.nba.com/stats", "https://www.nba.com/stats",
    ),
    _ArticleSeed(
        "news-film-weekend", "film", "新闻", "周末观影：给一部电影留出完整的注意力",
        "按叙事风格和观看心情挑选电影，区分院线上映、流媒体可看与值得重温的作品。",
        _DEMO_KEY_POINTS, 18, 5, 4, "BFI", "https://www.bfi.org.uk/", "https://www.bfi.org.uk/",
    ),
)

_PEOPLE_SEEDS: tuple[_ArticleSeed, ...] = (
    _ArticleSeed(
        "people-ai-researchers", "ai", "名人动态", "从研究者的公开表达，理解他们正在思考的问题",
        "关注公开演讲、研究文章与作品本身。把原话、媒体转述和我们的理解分开。",
        _DEMO_KEY_POINTS, 6, 5, 5, "Stanford HAI", "https://hai.stanford.edu/news", "https://hai.stanford.edu/news",
    ),
)

_CURATED = (
    ("ai", "从工具到伙伴：理解 Agent 的设计边界", _AGENTS_URL, "https://www.anthropic.com/engineering"),
    ("tech", "技术改变生活之前，我们该问哪些问题？", "https://www.ifixit.com/News", "https://www.ifixit.com/News"),
    ("github", "读懂一个开源项目：从 README 到真实使用", _OPEN_SOURCE_URL, "https://opensource.guide/"),
    ("finance", "理解风险，比追逐预测更重要", "https://www.investor.gov/", "https://www.investor.gov/"),
    ("us-china", "怎样阅读政策原文，而不被标题带走", "https://www.federalregister.gov/", "https://www.federalregister.gov/"),
    ("sports", "从战术与空间，重新看懂一场比赛", "https://www.nba.com/stats", "https://www.nba.com/stats"),
    ("film", "镜头之外：理解一部电影的表达", "https://www.bfi.org.uk/", "https://www.bfi.org.uk/"),
)

# 精选文章不受 24h 限制，故意设为几天前。/ Long reads are exempt from 24h, so they are days old.
_CURATED_SEEDS: tuple[_ArticleSeed, ...] = tuple(
    _ArticleSeed(
        f"curated-{index + 1}", domain_slug, "精选文章", title,
        "精选长文样稿 · 聚焦长期值得理解的问题，保留关键摘要、背景分析与参考资料，适合慢下来阅读。",
        ("这是一篇精选文章的版式演示，并非已检索到的完整文章。", "正式版会说明作者、发布日期、推荐理由及原文出处。"),
        48 + index * 24, 5, 8, "相关参考资料", url, source_url,
    )
    for index, (domain_slug, title, url, source_url) in enumerate(_CURATED)
)


def demo_cluster_id(article_id: str) -> uuid.UUID:
    """
    演示事件聚类 ID / Demo event-cluster id.
    输入 / Input: article_id。
    输出 / Output: 由文章 ID 确定的 uuid5；同一文章每次都得到同一个 ID，重复写入不会产生新聚类。
                   A deterministic uuid5, so re-seeding never creates new clusters.
    """
    return uuid.uuid5(DEMO_CLUSTER_NAMESPACE, f"demo-cluster:{article_id}")


def _seed_to_article(seed: _ArticleSeed, now: datetime) -> DemoArticle:
    """
    种子转演示文章 / Seed to demo article.
    输入 / Input: seed、now（带时区）。
    输出 / Output: DemoArticle —— 发布时间 = now − hours_ago；首次收录时间 = 发布时间；
                   最新进展时间默认等于发布时间。/ published = now − hours_ago; first seen = published.
    """
    published_at = now - timedelta(hours=seed.hours_ago)
    latest_development_at = (
        published_at if seed.development_hours_ago is None else now - timedelta(hours=seed.development_hours_ago)
    )
    return DemoArticle(
        id=seed.id,
        domain_slug=seed.domain_slug,
        content_type=CONTENT_TYPE_CODES[seed.type_label],
        title=seed.title,
        summary=seed.summary,
        key_points=seed.key_points,
        published_at=published_at,
        first_seen_at=published_at,
        latest_development_at=latest_development_at,
        importance_score=seed.importance_score,
        reading_minutes=seed.reading_minutes,
        link=DemoLink(
            url=seed.url,
            publisher=seed.publisher,
            title=seed.title,
            published_at=published_at,
            source_url=seed.source_url,
        ),
    )


def build_demo_articles(now: datetime) -> list[DemoArticle]:
    """
    全部演示文章 / All demo articles.
    输入 / Input: now —— 必须带时区。/ must be timezone-aware.
    输出 / Output: 9 条新闻（含 1 条 30 小时前的过期条目）、1 条名人动态、7 篇精选文章。
                   Nine news items (one stale, 30h old), one people update and seven long reads.
    异常 / Raises: now 不带时区时抛 ValueError。/ ValueError for a naive datetime.
    """
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    return [_seed_to_article(seed, now) for seed in (*_NEWS_SEEDS, *_PEOPLE_SEEDS, *_CURATED_SEEDS)]


_REFRESH_SEED_TEMPLATES: tuple[tuple[str, str, str, int, str, str, str], ...] = (
    # (key, domain_slug, title, importance, publisher, url, source_url)
    ("finance", "finance", "看懂一份财报，先找到真正的收入来源", 6, "相关参考资料", "https://www.investor.gov/", "https://www.investor.gov/"),
    ("sports", "sports", "当比赛结束，哪些细节值得重新回看？", 5, "NBA Stats", "https://www.nba.com/stats", "https://www.nba.com/stats"),
    ("film", "film", "声音、节奏与剪辑，如何共同塑造一场戏？", 7, "BFI", "https://www.bfi.org.uk/", "https://www.bfi.org.uk/"),
)


def build_refresh_articles(now: datetime, run_tag: str) -> list[DemoArticle]:
    """
    模拟更新的新内容 / Articles added by one simulated refresh.
    输入 / Input: now（带时区）、run_tag（本次更新的短标记，用来生成不重复的 ID）。
    输出 / Output: 3 条新闻：发布于 30 分钟前，首次收录时间 = now（因此带「新」标记）。
                   Three news items published 30 minutes ago and first seen now (so they show "new").
    """
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    articles = []
    for key, domain_slug, title, importance, publisher, url, source_url in _REFRESH_SEED_TEMPLATES:
        seed = _ArticleSeed(
            f"refresh-{run_tag}-{key}", domain_slug, "新闻", title,
            "更新演示 · 本条由演示采集器加入，用来展示「新」标记与\"有 N 条新内容\"提示。",
            _DEMO_KEY_POINTS, 0.5, importance, 5, publisher, url, source_url,
        )
        articles.append(replace(_seed_to_article(seed, now), first_seen_at=now))
    return articles
