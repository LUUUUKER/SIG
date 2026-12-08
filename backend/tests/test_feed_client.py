"""
概览 / Overview
---------------
RSS 下载测试 FC1（阶段 4a，用 httpx.MockTransport，不联网）：成功与跳转返回内容；404、超时（单次等待与总耗时）、
内容过大、连不上、跳转过多都变成带中文原因的 FeedError。
Feed download tests with a mock transport: success, redirects, and every failure as a FeedError.

包含 / Contents
- 辅助 / Helpers: fetch(handler, clock)：用假网络下载 https://example.com/feed。
"""

from collections.abc import Callable

import httpx
import pytest

from app.pipeline.feed_client import (
    CONNECTION_MESSAGE,
    MAX_FEED_BYTES,
    TIMEOUT_MESSAGE,
    TOO_LARGE_MESSAGE,
    TOO_MANY_REDIRECTS_MESSAGE,
    FeedError,
    download,
    make_client,
)

Handler = Callable[[httpx.Request], httpx.Response]


def fetch(handler: Handler, clock: Callable[[], float] = lambda: 0.0) -> bytes:
    with make_client(httpx.MockTransport(handler)) as client:
        return download(client, "https://example.com/feed", clock)


def test_download_returns_the_body_and_follows_redirects() -> None:
    """FC1"""

    def redirect_once(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/feed":
            return httpx.Response(301, headers={"Location": "/new-feed"})
        return httpx.Response(200, content=b"moved")

    assert fetch(lambda request: httpx.Response(200, content=b"<rss/>")) == b"<rss/>"
    assert fetch(redirect_once) == b"moved"
    assert len(fetch(lambda request: httpx.Response(200, content=b"x" * MAX_FEED_BYTES))) == MAX_FEED_BYTES


def raise_read_timeout(request: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout("slow", request=request)


def raise_connect_error(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("refused", request=request)


@pytest.mark.parametrize(
    ("handler", "message"),
    [
        (lambda request: httpx.Response(404), "网站返回 404"),
        (lambda request: httpx.Response(200, content=b"x" * (MAX_FEED_BYTES + 1)), TOO_LARGE_MESSAGE),
        (lambda request: httpx.Response(302, headers={"Location": "/feed"}), TOO_MANY_REDIRECTS_MESSAGE),
        (raise_read_timeout, TIMEOUT_MESSAGE),
        (raise_connect_error, CONNECTION_MESSAGE),
    ],
)
def test_download_failures_have_user_facing_reasons(handler: Handler, message: str) -> None:
    """FC1"""
    with pytest.raises(FeedError) as raised:
        fetch(handler)
    assert raised.value.message == message


def test_download_limits_the_total_time() -> None:
    """FC1：数据一直在来、但总共超过 15 秒 → 中止。/ A slow trickle is cut off after 15 seconds."""
    times = iter([0.0, 15.1])
    with pytest.raises(FeedError) as raised:
        fetch(lambda request: httpx.Response(200, content=b"slow"), clock=lambda: next(times))
    assert raised.value.message == TIMEOUT_MESSAGE
