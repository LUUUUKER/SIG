"""
概览 / Overview
---------------
下载 RSS / Atom（阶段 4a）：限制总耗时（15 秒）、大小（5 MB，按解压后计算）与跳转次数（5 次），避免一个慢或异常的网站
拖住整次抓取。所有失败都转换成 FeedError，说明文字是给用户看的中文（显示在管理页"上次抓取"）。
Download feeds with limits on total time (15 s), decompressed size (5 MB) and redirects (5), so one slow
or misbehaving site cannot stall a run. Every failure becomes a FeedError with user-facing Chinese text.

包含 / Contents
- FeedError：下载或解析失败（feed_parser 也使用）。/ download or parse failure, also used by feed_parser.
- make_client(transport=None)：创建 HTTP 客户端；测试传入假的 transport，不联网。/ HTTP client; tests inject a transport.
- download(client, url, clock)：下载并返回原始字节。/ download the raw bytes.
"""

import time
from collections.abc import Callable

import httpx

DOWNLOAD_TIMEOUT_SECONDS = 15.0
MAX_FEED_BYTES = 5 * 1024 * 1024
MAX_REDIRECTS = 5
# 通用标识：有些网站会拒绝没有浏览器样式标识的请求 / generic agent; some sites reject bare HTTP clients.
REQUEST_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; RSS reader)",
    "Accept": "application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.8",
}

TIMEOUT_MESSAGE = "15 秒内没有下载完"
TOO_LARGE_MESSAGE = "内容超过 5 MB"
TOO_MANY_REDIRECTS_MESSAGE = "跳转次数过多"
CONNECTION_MESSAGE = "无法连接网站"


class FeedError(Exception):
    """
    信息源抓取失败 / A feed could not be fetched.
    属性 / Attributes: message —— 给用户看的原因。/ user-facing reason.
    """

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def make_client(transport: httpx.BaseTransport | None = None) -> httpx.Client:
    """
    创建 HTTP 客户端 / Create the HTTP client.
    输入 / Input: transport —— 测试用的假传输层；None 为真实网络。/ fake transport for tests; None = real network.
    输出 / Output: httpx.Client（自动跳转，调用方负责关闭，通常用 with）。/ close it, usually via `with`.
    """
    return httpx.Client(
        transport=transport,
        headers=REQUEST_HEADERS,
        timeout=DOWNLOAD_TIMEOUT_SECONDS,
        follow_redirects=True,
        max_redirects=MAX_REDIRECTS,
    )


def download(client: httpx.Client, url: str, clock: Callable[[], float] = time.monotonic) -> bytes:
    """
    下载 / Download.
    输入 / Input: client、url、clock（计时函数，测试可替换）。/ the clock is injectable for tests.
    输出 / Output: 响应内容（已解压的字节）。/ the decompressed body.
    异常 / Raises: FeedError。
    步骤 / Steps
    1. 发请求，边下载边读。/ Stream the response.
    2. 状态码不是 2xx → 失败。/ Non-2xx → failure.
    3. 每读一块就检查总耗时与总大小，超出立刻中止。httpx 的 timeout 只限制"两块数据之间"的等待，
       所以总耗时要自己算。/ Check total time and size per chunk; httpx only limits gaps between chunks.
    4. httpx 的各类异常转成 FeedError。/ Map httpx exceptions.
    """
    deadline = clock() + DOWNLOAD_TIMEOUT_SECONDS
    body = bytearray()
    try:
        with client.stream("GET", url) as response:  # 步骤 1 / Step 1
            if not response.is_success:  # 步骤 2 / Step 2
                raise FeedError(f"网站返回 {response.status_code}")
            for chunk in response.iter_bytes():  # 步骤 3 / Step 3
                body.extend(chunk)
                if len(body) > MAX_FEED_BYTES:
                    raise FeedError(TOO_LARGE_MESSAGE)
                if clock() > deadline:
                    raise FeedError(TIMEOUT_MESSAGE)
    except httpx.TimeoutException:  # 步骤 4 / Step 4（先判断子类 / subclasses first）
        raise FeedError(TIMEOUT_MESSAGE) from None
    except httpx.TooManyRedirects:
        raise FeedError(TOO_MANY_REDIRECTS_MESSAGE) from None
    except (httpx.HTTPError, httpx.InvalidURL):
        raise FeedError(CONNECTION_MESSAGE) from None
    return bytes(body)
