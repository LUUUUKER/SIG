"""
概览 / Overview
---------------
原文正文测试 PT1（阶段 4b-1，不需要数据库；用 httpx.MockTransport，不联网）：
- 文章网页 → 只留正文（去掉导航与页脚）；
- 404、没有正文的网页、不是网页的内容 → None；
- 很长的正文截到 MAX_PAGE_TEXT_CHARS。
Page text tests: main text only, None on failure or no text, and the length cap.

包含 / Contents
- ARTICLE_HTML、LONG_HTML：测试网页。/ test pages.
- web_client(pages)：路径 → 内容或状态码的假网络。/ fake network keyed by path.
"""

import httpx

from app.pipeline.feed_client import make_client
from app.pipeline.page_text import MAX_PAGE_TEXT_CHARS, page_text

ARTICLE_HTML = b"""<html><head><title>T</title></head><body>
<nav><a href="/">Home</a> <a href="/menu">Menu item</a></nav>
<article><h1>Big news today</h1>
<p>The first paragraph explains what happened in considerable detail, with several facts about the launch and its timing.</p>
<p>The second paragraph adds context from analysts, who expect the change to affect prices over the next year.</p>
</article>
<footer>Copyright 2026 Example Media. All rights reserved.</footer></body></html>"""
LONG_HTML = (
    "<html><body><article>"
    + "".join(f"<p>Paragraph number {number} describes a distinct fact about event {number}, including the place, the people involved and what changed.</p>" for number in range(250))
    + "</article></body></html>"
).encode()


def web_client(pages: dict[str, bytes | int]) -> httpx.Client:
    """假网络：路径 → 内容或错误状态码；没列出的返回 404 / Fake network: path → body or status; others 404."""

    def handle(request: httpx.Request) -> httpx.Response:
        page = pages.get(request.url.path, 404)
        return httpx.Response(page) if isinstance(page, int) else httpx.Response(200, content=page)

    return make_client(httpx.MockTransport(handle))


def test_page_text_keeps_the_main_text_or_returns_none() -> None:
    """PT1"""
    client = web_client(
        {
            "/article": ARTICLE_HTML,
            "/empty": b"<html><body></body></html>",
            "/binary": b"%PDF-1.4 \x00\x01\x02",
            "/long": LONG_HTML,
        }
    )

    text = page_text(client, "https://example.com/article")

    assert text is not None
    assert "The first paragraph explains what happened" in text and "The second paragraph adds context" in text
    assert "Menu item" not in text and "Copyright" not in text
    assert page_text(client, "https://example.com/missing") is None
    assert page_text(client, "https://example.com/empty") is None
    assert page_text(client, "https://example.com/binary") is None
    long_text = page_text(client, "https://example.com/long")
    assert long_text is not None and len(long_text) == MAX_PAGE_TEXT_CHARS
