"""
概览 / Overview
---------------
抓原文正文（阶段 4b-1）：RSS 里的内容太短时，下载文章网页，用 trafilatura 去掉导航、广告、页脚，只留正文。
下载沿用 feed_client 的限制（15 秒、5 MB、最多 5 次跳转、通用 UA）；任何失败都返回 None，由调用方改用 RSS 内容，
不重试、不绕付费墙（付费墙页面通常只能取到导语，取到什么用什么）。
Fetch an article's main text when the RSS content is too short: download the page with the feed client's
limits and let trafilatura strip navigation, ads and footers. Any failure returns None so the caller falls
back to the RSS content; no retries and no paywall workarounds.

包含 / Contents
- MAX_PAGE_TEXT_CHARS：正文最多保留的字符数（与 RSS 内容上限一致）。/ cap, same as RSS content.
- page_text(client, url)：返回正文或 None。/ the main text or None.
"""

import logging

import httpx
import trafilatura

from app.pipeline.feed_client import FeedError, download

MAX_PAGE_TEXT_CHARS = 20_000

logger = logging.getLogger(__name__)


def page_text(client: httpx.Client, url: str) -> str | None:
    """
    抓原文正文 / Fetch a page's main text.
    输入 / Input: client（make_client 创建，测试可注入假网络）、url。
    输出 / Output: 去空白后的正文（最多 MAX_PAGE_TEXT_CHARS 字符）；打不开、不是网页或没有正文 → None。
                   The stripped main text, capped; None when the page fails or has no text.
    算法 / Algorithm: trafilatura 按网页结构与文字密度判断哪部分是正文（自动识别编码）。
                      trafilatura picks the main content by structure and text density, detecting the encoding.
    步骤 / Steps
    1. 下载（沿用 feed_client 的时间、大小、跳转限制）；失败 → None。/ Download; failure → None.
    2. 提取正文；没有正文 → None。/ Extract; nothing → None.
    3. 截断到上限。/ Cap the length.
    """
    try:
        data = download(client, url)  # 步骤 1 / Step 1
    except FeedError as error:
        logger.info("原文抓取失败 / page fetch failed: %s (%s)", url, error.message)
        return None
    text = (trafilatura.extract(data) or "").strip()  # 步骤 2 / Step 2
    if text == "":
        return None
    return text[:MAX_PAGE_TEXT_CHARS]  # 步骤 3 / Step 3
