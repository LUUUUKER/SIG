"""
概览 / Overview
---------------
为 sig 对话准备"材料"（阶段 3b）：根据用户所在的页面，从数据库取出要给模型看的文章，编号 1…N。
- 文章页：当前文章（完整：摘要、要点、原文出处、已缓存的深度分析）+ 同一事件的其他文章（最多 3 篇）。
  文章不存在时改用信息流材料并附说明；归档领域的文章仍可讨论（收藏永久保留，与文章详情接口一致）。
- 信息流页（首页、领域、收藏、管理页）：24 小时信息流按重要度取前 20 篇（摘要截到 200 字）。
- 活动页：没有材料，只附"活动搜索尚未接入"的说明。
Builds the numbered materials the model sees, based on the page the user is on: the open article
(in full) plus up to 3 articles about the same event; the top 20 feed articles by importance; or nothing
for the events page.

包含 / Contents
- ChatMaterial：一篇材料（编号、文章信息、是否演示）。/ one numbered article.
- ChatContext：页面类型、页面名称、材料、补充说明；uses_demo_content。/ the assembled context.
- build_chat_context(session, context_ref, now, include_demo=True)：入口（4b-2：信息流材料与信息流页一致，
  真实模式不含演示文章）。/ entry point; feed materials follow the feed's demo rule (4b-2).
- 内部 / Internal: to_material(...)、truncate(...)、feed_materials(...)、article_materials(...)。
"""

from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy.orm import Session

from app.models import Article
from app.repositories import analyses as analyses_repo
from app.repositories import articles as articles_repo
from app.schemas.chat import ContextRefIn
from app.services.freshness import curated_since, feed_window

FEED_MATERIAL_LIMIT = 20
CLUSTER_SIBLING_LIMIT = 3
BRIEF_SUMMARY_MAX_CHARS = 200
ARTICLE_UNAVAILABLE_NOTE = "用户刚才所在的文章已经不存在，下面改为提供最近 24 小时信息流中的文章。"
EVENTS_NOTE = "用户正在看近期活动页。活动搜索尚未接入真实来源，目前没有任何活动数据，不要编造活动。"


@dataclass(frozen=True)
class ChatMaterial:
    """一篇材料 / One numbered article given to the model."""

    index: int
    article_id: str
    title: str
    domain_name: str
    content_type: str
    published_at: datetime
    summary: str
    key_points: tuple[str, ...] = ()
    publisher: str | None = None
    url: str | None = None
    analysis: str | None = None
    is_demo: bool = False


@dataclass(frozen=True)
class ChatContext:
    """对话上下文 / What the model is told about the user's page."""

    kind: str
    label: str
    materials: list[ChatMaterial] = field(default_factory=list)
    note: str | None = None

    @property
    def uses_demo_content(self) -> bool:
        """材料里是否有演示文章 / Whether any material is demo content."""
        return any(material.is_demo for material in self.materials)


def truncate(text: str, max_chars: int) -> str:
    """截断 / Cut to max_chars, adding "…" when shortened."""
    return text if len(text) <= max_chars else f"{text[:max_chars]}…"


def to_material(index: int, article: Article, *, full: bool, analysis: str | None = None) -> ChatMaterial:
    """
    文章 → 材料 / Article to material.
    输入 / Input: index（编号）、article、full（完整：全文摘要与要点；否则摘要截到 200 字、不带要点）、analysis。
    输出 / Output: ChatMaterial；原文出处取第一条原文链接。/ the first source link is used.
    """
    first_source = article.sources[0] if article.sources else None
    return ChatMaterial(
        index=index,
        article_id=article.id,
        title=article.title,
        domain_name=article.domain.name,
        content_type=article.content_type,
        published_at=article.published_at,
        summary=article.summary if full else truncate(article.summary, BRIEF_SUMMARY_MAX_CHARS),
        key_points=tuple(article.key_points) if full else (),
        publisher=first_source.publisher if first_source else None,
        url=first_source.url if first_source else None,
        analysis=analysis,
        is_demo=article.is_demo,
    )


def feed_materials(session: Session, now: datetime, include_demo: bool) -> list[ChatMaterial]:
    """
    信息流材料 / Feed materials.
    步骤 / Steps: 1. 取信息流候选（与信息流页相同：24h 窗口、精选 14 天、排除归档领域、按 include_demo 含或不含演示文章）。
    2. 按重要度、再按发布时间倒序。3. 取前 20 篇。
    """
    window_start, window_end = feed_window(now)
    candidates = articles_repo.list_feed_candidates(  # 步骤 1 / Step 1
        session, window_start, window_end, curated_since(now), include_demo
    )
    ranked = sorted(candidates, key=lambda article: (-article.importance_score, -article.published_at.timestamp()))  # 步骤 2
    return [to_material(position, article, full=False) for position, article in enumerate(ranked[:FEED_MATERIAL_LIMIT], 1)]  # 步骤 3


def article_materials(session: Session, article: Article) -> list[ChatMaterial]:
    """
    文章页材料 / Article-page materials.
    步骤 / Steps: 1. 当前文章为 [1]（完整，带已缓存的深度分析）。2. 同一事件的其他文章为 [2]… （简要）。
    """
    cached_analysis = analyses_repo.get(session, article.id)
    analysis_text = None
    if cached_analysis is not None:
        analysis_text = f"{cached_analysis.analysis}\n待观察：{cached_analysis.open_questions}"
    materials = [to_material(1, article, full=True, analysis=analysis_text)]  # 步骤 1 / Step 1
    siblings = articles_repo.list_cluster_siblings(session, article, CLUSTER_SIBLING_LIMIT)
    materials += [to_material(position, sibling, full=False) for position, sibling in enumerate(siblings, 2)]  # 步骤 2
    return materials


def build_chat_context(
    session: Session, context_ref: ContextRefIn, now: datetime, include_demo: bool = True
) -> ChatContext:
    """
    组装对话上下文 / Build the chat context.
    输入 / Input: session、context_ref（用户发送时所在的页面）、now、include_demo（4b-2：信息流材料是否含演示文章）。
    输出 / Output: ChatContext。
    步骤 / Steps
    1. 活动页 → 无材料 + 活动说明。/ Events page: no materials, a note.
    2. 文章页且文章存在 → 文章材料。/ Article page: article materials.
    3. 文章不存在 → 信息流材料 + 说明。/ Missing article: feed materials with a note.
    4. 其他（信息流页）→ 信息流材料。/ Otherwise: feed materials.
    """
    if context_ref.kind == "events":
        return ChatContext(kind="events", label=context_ref.label, note=EVENTS_NOTE)  # 步骤 1 / Step 1
    if context_ref.kind == "article":
        article = articles_repo.get(session, context_ref.id) if context_ref.id else None
        if article is not None:
            return ChatContext(kind="article", label=context_ref.label, materials=article_materials(session, article))  # 步骤 2
        return ChatContext(  # 步骤 3 / Step 3
            kind="article",
            label=context_ref.label,
            materials=feed_materials(session, now, include_demo),
            note=ARTICLE_UNAVAILABLE_NOTE,
        )
    return ChatContext(kind="feed", label=context_ref.label, materials=feed_materials(session, now, include_demo))  # 步骤 4
