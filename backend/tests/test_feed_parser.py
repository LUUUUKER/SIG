"""
概览 / Overview
---------------
RSS / Atom 解析测试 FP1–FP2（阶段 4a，不需要数据库，不联网）：
- FP1：RSS 与 Atom 都能解析成统一的条目；正文优先全文、去掉 HTML 与脚本；带时区的时间换算成 UTC；html_to_text。
- FP2：内容不是 RSS / Atom → FeedError；空的 RSS → 空列表；缺标题、缺网址、网址不是 http(s) 的条目跳过；
  没给时间 → None；没给唯一标识 → 用网址；过长的唯一标识 → 哈希。
Feed parsing tests: RSS and Atom, HTML stripping, UTC times, and malformed input.
"""

from datetime import UTC, datetime

import pytest

from app.pipeline.feed_client import FeedError
from app.pipeline.feed_parser import MAX_KEY_CHARS, NOT_A_FEED_MESSAGE, FeedEntry, html_to_text, parse_feed

RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel><title>示例</title>
<item>
  <title>Agents &amp; tools</title><link>https://example.com/a</link><guid isPermaLink="false">guid-1</guid>
  <pubDate>Sun, 6 Dec 2026 21:46:47 EST</pubDate><description>short</description>
  <content:encoded><![CDATA[<p>One <b>bold</b></p><script>bad()</script><p>Two &amp; three</p>]]></content:encoded>
</item>
</channel></rss>"""

ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"><title>示例</title>
<entry>
  <id>tag:example.com,2026:1</id><title>中文标题</title><link href="https://example.com/atom"/>
  <updated>2026-12-06T20:05:21-05:00</updated><summary type="html">&lt;p&gt;摘要&lt;/p&gt;</summary>
</entry></feed>"""


def test_parse_rss_and_atom() -> None:
    """FP1"""
    assert parse_feed(RSS.encode()) == [
        FeedEntry(
            external_id="guid-1",
            url="https://example.com/a",
            title="Agents & tools",
            content="One bold\nTwo & three",
            published_at=datetime(2026, 12, 7, 2, 46, 47, tzinfo=UTC),
        )
    ]
    assert parse_feed(ATOM.encode()) == [
        FeedEntry(
            external_id="tag:example.com,2026:1",
            url="https://example.com/atom",
            title="中文标题",
            content="摘要",
            published_at=datetime(2026, 12, 7, 1, 5, 21, tzinfo=UTC),
        )
    ]


def test_html_to_text() -> None:
    """FP1"""
    assert html_to_text("<p>a  <b>b</b></p>\n<style>p{}</style><p>c&nbsp;d<br>e</p>") == "a b\nc d\ne"
    assert html_to_text("没有标签 1 < 2") == "没有标签 1 < 2"
    assert html_to_text("") == ""


@pytest.mark.parametrize("data", [b"", b"plain text", b"<html><body><p>hi</p></body></html>"])
def test_content_that_is_not_a_feed_is_rejected(data: bytes) -> None:
    """FP2"""
    with pytest.raises(FeedError) as raised:
        parse_feed(data)
    assert raised.value.message == NOT_A_FEED_MESSAGE


def test_unusable_entries_are_skipped_and_missing_fields_tolerated() -> None:
    """FP2"""
    long_id = "x" * (MAX_KEY_CHARS + 1)
    rss = f"""<rss version="2.0"><channel><title>t</title>
    <item><title>没有网址</title><guid isPermaLink="false">g</guid></item>
    <item><title>危险网址</title><link>javascript:alert(1)</link></item>
    <item><link>https://example.com/no-title</link></item>
    <item><title>没有时间</title><link>https://example.com/ok</link></item>
    <item><title>标识过长</title><link>https://example.com/long</link><guid isPermaLink="false">{long_id}</guid></item>
    </channel></rss>"""

    entries = parse_feed(rss.encode())

    assert [entry.title for entry in entries] == ["没有时间", "标识过长"]
    assert (entries[0].external_id, entries[0].content, entries[0].published_at) == ("https://example.com/ok", "", None)
    assert entries[1].external_id.startswith("sha256:") and len(entries[1].external_id) <= MAX_KEY_CHARS
    assert parse_feed(b'<rss version="2.0"><channel><title>t</title></channel></rss>') == []
