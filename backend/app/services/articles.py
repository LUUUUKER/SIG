"""
概览 / Overview
---------------
文章读取与深度分析（懒生成并缓存）。分析由可替换的生成器产生：阶段 2 用演示生成器，阶段 3 换成 LLM。
Article reads and the lazily generated, cached deep analysis. Analyses come from a swappable generator:
the demo generator in phase 2, an LLM from phase 3.

包含 / Contents
- GeneratedAnalysis、AnalysisGenerator（Protocol）、DemoAnalysisGenerator。
- get_analysis_generator()：路由依赖，返回当前使用的生成器。/ route dependency for the generator.
- get_article(session, article_id)：不存在抛 NotFoundError。/ raises NotFoundError when missing.
- get_or_create_analysis(session, article_id, generator)：有缓存直接返回，没有就生成、写入并提交。
"""

from dataclasses import dataclass
from typing import Protocol

from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import Article, ArticleAnalysis
from app.repositories import analyses as analyses_repo
from app.repositories import articles as articles_repo


@dataclass(frozen=True)
class GeneratedAnalysis:
    analysis: str
    open_questions: str
    generator: str
    is_demo: bool


class AnalysisGenerator(Protocol):
    def generate(self, article: Article) -> GeneratedAnalysis: ...


class DemoAnalysisGenerator:
    """演示生成器：固定文本，明确标注演示 / Demo generator returning fixed text marked as demo."""

    def generate(self, article: Article) -> GeneratedAnalysis:
        """
        生成演示分析 / Generate a demo analysis.
        输入 / Input: article（阶段 2 不读取内容）。/ unused in phase 2.
        输出 / Output: 与前端演示一致的文本，generator="demo"、is_demo=True。
        """
        return GeneratedAnalysis(
            analysis=(
                "（演示）一个有用的解读，应先说明证据能够支持什么，再讨论可能的影响。"
                "将事实、不同观点与分析分开，让你既能快速理解，也能回到来源作出自己的判断。"
            ),
            open_questions=(
                "这件事与之前的进展有什么不同？哪些说法有原始资料支持？"
                "如果出现新的证据，判断需要怎样改变？这些问题都可以在右侧继续和 sig 讨论。"
            ),
            generator="demo",
            is_demo=True,
        )


def get_analysis_generator() -> AnalysisGenerator:
    """当前生成器 / The generator in use (demo in phase 2)."""
    return DemoAnalysisGenerator()


def get_article(session: Session, article_id: str) -> Article:
    """
    取文章 / Get an article.
    输出 / Output: 含领域、聚类、原文链接的文章（归档领域的文章同样可读）。/ archived domains included.
    异常 / Raises: NotFoundError。
    """
    article = articles_repo.get(session, article_id)
    if article is None:
        raise NotFoundError(f"找不到文章：{article_id}")
    return article


def get_or_create_analysis(session: Session, article_id: str, generator: AnalysisGenerator) -> ArticleAnalysis:
    """
    取或生成分析 / Get or create the analysis.
    步骤 / Steps
    1. 文章必须存在，否则 NotFoundError。/ The article must exist.
    2. 有缓存 → 直接返回。/ Cached → return it.
    3. 没有 → 生成，INSERT … ON CONFLICT DO NOTHING 写入，提交。/ Generate, insert-unless-present, commit.
    4. 重新读取并返回（并发时读到先写入的那份）。/ Re-read; with concurrency this is the first writer's row.
    """
    article = get_article(session, article_id)  # 步骤 1 / Step 1
    cached = analyses_repo.get(session, article_id)  # 步骤 2 / Step 2
    if cached is not None:
        return cached
    generated = generator.generate(article)  # 步骤 3 / Step 3
    analyses_repo.insert_if_absent(
        session,
        article_id=article_id,
        analysis=generated.analysis,
        open_questions=generated.open_questions,
        generator=generated.generator,
        is_demo=generated.is_demo,
    )
    session.commit()
    stored = analyses_repo.get(session, article_id)  # 步骤 4 / Step 4
    if stored is None:  # 理论上不会发生 / should never happen
        raise NotFoundError(f"分析写入失败：{article_id}")
    return stored
