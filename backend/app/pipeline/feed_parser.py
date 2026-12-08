"""
概览 / Overview
---------------
解析 RSS / Atom（阶段 4a）：用 feedparser 把不同格式统一成 FeedEntry，正文去掉 HTML 只留文字，时间统一为 UTC。
Parse RSS / Atom with feedparser into uniform FeedEntry objects: HTML stripped to text, times in UTC.

包含 / Contents
- FeedEntry：一个条目（唯一标识、网址、标题、正文、发布时间）。/ one entry.
- parse_feed(data)：字节 → 条目列表；不是 RSS / Atom 抛 FeedError。/ bytes → entries.
- html_to_text(html)：HTML → 纯文字（块级标签换行，去掉脚本与样式）。/ HTML → plain text.
- 内部 / Internal: _TextExtractor、entry_key(raw_id)、entry_text(raw_entry)、entry_time(raw_entry)。
"""

import calendar
import hashlib
import io
from dataclasses import dataclass
from datetime import UTC, datetime
from html.parser import HTMLParser
from typing import Any

import feedparser

from app.pipeline.feed_client import FeedError

NOT_A_FEED_MESSAGE = "网址内容不是 RSS / Atom"
MAX_CONTENT_CHARS = 20_000
MAX_KEY_CHARS = 512

_SKIPPED_TAGS = {"script", "style"}
_BLOCK_TAGS = {"p", "div", "br", "li", "ul", "ol", "tr", "table", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6"}


@dataclass(frozen=True)
class FeedEntry:
    """
    一个条目 / One feed entry.
    字段 / Fields
    - external_id：信息源内的唯一标识，用于去重。/ unique within its source; used to skip known entries.
    - url：原文网址（一定是 http / https）。/ always http(s).
    - title：单行标题。/ single-line title.
    - content：纯文字正文或摘要，可能为空。/ plain text, possibly empty.
    - published_at：发布时间（UTC）；信息源没给则为 None。/ UTC, or None when missing.
    """

    external_id: str
    url: str
    title: str
    content: str
    published_at: datetime | None


class _TextExtractor(HTMLParser):
    """收集文字 / Collect text: newline at block tags, script and style dropped."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _SKIPPED_TAGS:
            self._skip_depth += 1
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIPPED_TAGS:
            self._skip_depth = max(self._skip_depth - 1, 0)
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self.parts.append(data)


def html_to_text(html: str) -> str:
    """
    HTML → 纯文字 / HTML to plain text.
    输出 / Output: 每个段落一行，行内空白合并，没有空行；不含 PostgreSQL 不接受的 NUL 字符。
                   One line per block, whitespace collapsed, no blank lines, no NUL characters.
    """
    extractor = _TextExtractor()
    extractor.feed(html.replace("\x00", ""))
    extractor.close()
    lines = (" ".join(line.split()) for line in "".join(extractor.parts).split("\n"))
    return "\n".join(line for line in lines if line)


def entry_key(raw_id: str) -> str:
    """唯一标识；超过数据库列宽时改用 SHA-256 / The entry's key, hashed when too long for the column."""
    if len(raw_id) <= MAX_KEY_CHARS:
        return raw_id
    return f"sha256:{hashlib.sha256(raw_id.encode()).hexdigest()}"


def entry_text(raw_entry: Any) -> str:
    """正文：优先全文（content），没有或更短则用摘要（summary）/ Full content or summary, whichever is longer."""
    candidates = [item.get("value") or "" for item in raw_entry.get("content", [])]
    candidates.append(raw_entry.get("summary") or "")
    return max((html_to_text(candidate) for candidate in candidates), key=len)[:MAX_CONTENT_CHARS]


def entry_time(raw_entry: Any) -> datetime | None:
    """发布时间（没有则用更新时间），feedparser 已换算成 UTC / Published, else updated; already UTC."""
    parsed_time = raw_entry.get("published_parsed") or raw_entry.get("updated_parsed")
    if parsed_time is None:
        return None
    return datetime.fromtimestamp(calendar.timegm(parsed_time), tz=UTC)


def parse_feed(data: bytes) -> list[FeedEntry]:
    """
    解析 / Parse.
    输入 / Input: data —— 下载到的原始字节。/ raw bytes.
    输出 / Output: 条目列表，保持原顺序。/ entries in the original order.
    异常 / Raises: FeedError —— 内容不是 RSS / Atom。
    步骤 / Steps
    1. 包成 BytesIO 交给 feedparser（直接传字节会被它当成网址或文件名去打开）。
       Wrap in BytesIO: given raw bytes, feedparser may try to open them as a URL or file name.
    2. 识别不出格式版本 → 不是 RSS / Atom。/ No recognized version → not a feed.
    3. 逐条转换；缺标题或网址不是 http(s)（例如 javascript:）的跳过。
       Convert entries, skipping those without a title or an http(s) link.
    """
    parsed = feedparser.parse(io.BytesIO(data))  # 步骤 1 / Step 1
    if not parsed.get("version"):  # 步骤 2 / Step 2
        raise FeedError(NOT_A_FEED_MESSAGE)
    entries: list[FeedEntry] = []
    for raw_entry in parsed.entries:  # 步骤 3 / Step 3
        url = (raw_entry.get("link") or "").strip()
        title = " ".join(html_to_text(raw_entry.get("title") or "").split())
        if title == "" or not url.lower().startswith(("http://", "https://")):
            continue
        entries.append(
            FeedEntry(
                external_id=entry_key(raw_entry.get("id") or url),
                url=url,
                title=title,
                content=entry_text(raw_entry),
                published_at=entry_time(raw_entry),
            )
        )
    return entries
