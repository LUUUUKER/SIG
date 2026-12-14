"""
概览 / Overview
---------------
大模型适配层测试 LP1–LP3、CF1（阶段 3a，全部不联网）：
- LP1：FakeLLMProvider 按顺序回复（用完重复最后一条）、记录请求、预设错误时抛出。
- LP2：OpenAIProvider 用注入的假 client——发给 SDK 的参数（模型、instructions、input、输出上限）正确；
  读出文本（去空白）、实际模型名、token 数；status=incomplete → truncated；usage 缺失按 0；空文本 → upstream 错误。
- LP3：SDK 异常 → LLMError：超时 → timeout、429 → rate_limited、401 / 403 → auth、连接失败与 500 → upstream；
  错误说明不含密钥，也不带原始异常链。
- CF1：build_llm_provider——没有 key、没有模型名、key 为空白 → None；都有 → OpenAIProvider；repr 不显示密钥；
  默认超时 30 秒、输出上限 4000（4b-1 起）。
- LP1+（3c-1）：FakeReply 可带工具调用，普通字符串回复没有工具调用。
- LP4（3c-1）：请求带工具 → 以严格模式的函数工具发送；返回中的 function_call 读成 LLMToolCall（参数不是 JSON 对象的丢弃）；
  只有工具调用、没有文字时不报错；文字为空且没有有效工具调用 → upstream 错误。
- LP5（4b-1）：请求带 response_format → 以严格模式的 text.format（json_schema）发送，不带时不发送；parse_json_object
  读出对象；被截断、不是 JSON、不是对象 → InvalidOutputError；假模型可返回被截断的回答，也可按顺序抛出预设的 LLMError。
- CF2（4b-1）：筛选、撰写、聊天各用各的模型配置，没填（或空白）就用 OPENAI_MODEL；只填了筛选模型时只有筛选可用；
  筛选门槛默认 5，超出 0–10 报错。
LLM adapter tests, all offline: the fake, the OpenAI provider with an injected client, error mapping
and the factory.

包含 / Contents
- 辅助 / Helpers: FakeResponses（记录 create 参数，返回预设响应或抛出预设异常）、make_provider(...)、settings_for(...)。
"""

from types import SimpleNamespace
from typing import Any

import httpx2
import openai
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.llm.factory import build_llm_provider
from app.llm.fake_provider import FakeLLMProvider, FakeReply
from app.llm.openai_provider import ERROR_MESSAGES, OpenAIProvider
from app.llm.provider import (
    NOT_JSON_MESSAGE,
    TRUNCATED_MESSAGE,
    InvalidOutputError,
    LLMError,
    LLMMessage,
    LLMRequest,
    LLMResponseFormat,
    LLMResult,
    LLMTool,
    LLMToolCall,
    parse_json_object,
)

SECRET_KEY = "sk-test-secret-123456"
DATABASE_URL = "postgresql+psycopg://sig:secret@db:5432/sig"
REQUEST = LLMRequest(
    purpose="chat",
    messages=[
        LLMMessage("system", "你是 sig"),
        LLMMessage("user", "你好"),
        LLMMessage("system", "用中文回答"),
        LLMMessage("assistant", "你好，有什么想聊的？"),
        LLMMessage("user", "今天值得读什么？"),
    ],
)


class FakeResponses:
    """假 client.responses：记录调用参数 / Records create() kwargs and returns or raises."""

    def __init__(self, response: Any = None, error: Exception | None = None) -> None:
        self.calls: list[dict[str, Any]] = []
        self._response = response
        self._error = error

    def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if self._error is not None:
            raise self._error
        return self._response


def make_provider(responses: FakeResponses) -> OpenAIProvider:
    """注入假 client 的 OpenAIProvider / A provider with the fake client."""
    return OpenAIProvider(
        api_key=SECRET_KEY,
        model="configured-model",
        timeout_seconds=5,
        max_output_tokens=800,
        client=SimpleNamespace(responses=responses),
    )


def settings_for(**overrides: Any) -> Settings:
    """不读 .env 的配置 / Settings that ignore the repo .env."""
    return Settings(_env_file=None, database_url=DATABASE_URL, **overrides)


def test_fake_provider_replies_in_order_records_requests_and_raises() -> None:
    """LP1"""
    provider = FakeLLMProvider(replies=["一", "二"], input_tokens=3, output_tokens=4)

    texts = [provider.complete(REQUEST).text for _ in range(3)]

    assert texts == ["一", "二", "二"]
    assert provider.requests == [REQUEST, REQUEST, REQUEST]
    assert provider.complete(REQUEST).input_tokens == 3

    failing = FakeLLMProvider(error=LLMError("timeout", "超时"))
    with pytest.raises(LLMError) as raised:
        failing.complete(REQUEST)
    assert raised.value.kind == "timeout"
    assert failing.requests == [REQUEST]


def test_openai_provider_sends_the_request_and_reads_the_response() -> None:
    """LP2"""
    response = SimpleNamespace(
        output_text="  今天推荐两篇。 ",
        model="actual-model-2026",
        usage=SimpleNamespace(input_tokens=120, output_tokens=30),
        status="completed",
    )
    responses = FakeResponses(response)
    provider = make_provider(responses)

    result = provider.complete(REQUEST)

    assert responses.calls == [
        {
            "model": "configured-model",
            "instructions": "你是 sig\n\n用中文回答",
            "input": [
                {"role": "user", "content": "你好"},
                {"role": "assistant", "content": "你好，有什么想聊的？"},
                {"role": "user", "content": "今天值得读什么？"},
            ],
            "max_output_tokens": 800,
        }
    ]
    assert (result.text, result.model, result.input_tokens, result.output_tokens, result.truncated) == (
        "今天推荐两篇。",
        "actual-model-2026",
        120,
        30,
        False,
    )

    capped = LLMRequest(purpose="chat", messages=[LLMMessage("user", "嗨")], max_output_tokens=100)
    incomplete = SimpleNamespace(output_text="说到一半", model=None, usage=None, status="incomplete")
    responses = FakeResponses(incomplete)
    result = make_provider(responses).complete(capped)
    assert "instructions" not in responses.calls[0]
    assert responses.calls[0]["max_output_tokens"] == 100
    assert (result.model, result.input_tokens, result.output_tokens, result.truncated) == ("configured-model", 0, 0, True)

    empty = SimpleNamespace(output_text="  ", model="m", usage=None, status="completed")
    with pytest.raises(LLMError) as raised:
        make_provider(FakeResponses(empty)).complete(REQUEST)
    assert raised.value.kind == "upstream"


@pytest.mark.parametrize(
    ("make_error", "expected_kind"),
    [
        (lambda request: openai.APITimeoutError(request=request), "timeout"),
        (
            lambda request: openai.RateLimitError(
                f"Rate limit for {SECRET_KEY}", response=httpx2.Response(429, request=request), body=None
            ),
            "rate_limited",
        ),
        (
            lambda request: openai.AuthenticationError(
                f"Incorrect API key provided: {SECRET_KEY}", response=httpx2.Response(401, request=request), body=None
            ),
            "auth",
        ),
        (
            lambda request: openai.PermissionDeniedError(
                "forbidden", response=httpx2.Response(403, request=request), body=None
            ),
            "auth",
        ),
        (lambda request: openai.APIConnectionError(request=request), "upstream"),
        (
            lambda request: openai.InternalServerError(
                "server error", response=httpx2.Response(500, request=request), body=None
            ),
            "upstream",
        ),
    ],
)
def test_openai_provider_maps_sdk_errors(make_error: Any, expected_kind: str) -> None:
    """LP3"""
    request = httpx2.Request("POST", "https://api.openai.com/v1/responses")
    provider = make_provider(FakeResponses(error=make_error(request)))

    with pytest.raises(LLMError) as raised:
        provider.complete(REQUEST)

    assert raised.value.kind == expected_kind
    assert str(raised.value) == ERROR_MESSAGES[expected_kind]  # type: ignore[index]
    assert SECRET_KEY not in str(raised.value)
    assert raised.value.__cause__ is None and raised.value.__suppress_context__


def test_build_llm_provider_needs_both_key_and_model_and_hides_the_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """CF1"""
    for name in ("OPENAI_API_KEY", "OPENAI_MODEL"):
        monkeypatch.delenv(name, raising=False)

    assert build_llm_provider(settings_for()) is None
    assert build_llm_provider(settings_for(openai_api_key=SECRET_KEY)) is None
    assert build_llm_provider(settings_for(openai_api_key="   ", openai_model="m")) is None
    assert build_llm_provider(settings_for(openai_api_key=SECRET_KEY, openai_model=" ")) is None

    settings = settings_for(openai_api_key=SECRET_KEY, openai_model=" configured-model ")
    provider = build_llm_provider(settings)

    assert isinstance(provider, OpenAIProvider)
    assert provider.model == "configured-model"
    assert settings.llm_timeout_seconds == 30 and settings.llm_max_output_tokens == 4000
    assert SECRET_KEY not in repr(provider)
    assert SECRET_KEY not in repr(settings) and SECRET_KEY not in str(settings)


def test_fake_provider_can_return_tool_calls() -> None:
    """LP1+"""
    archive = LLMToolCall(name="archive_domain", arguments={"domain": "D6"})
    provider = FakeLLMProvider(replies=[FakeReply(tool_calls=[archive]), "文字回复"])

    first, second = provider.complete(REQUEST), provider.complete(REQUEST)

    assert (first.text, first.tool_calls) == ("", [archive])
    assert (second.text, second.tool_calls) == ("文字回复", [])


def test_openai_provider_sends_strict_tools_and_reads_tool_calls() -> None:
    """LP4"""
    parameters = {"type": "object", "properties": {"domain": {"type": "string"}}, "required": ["domain"], "additionalProperties": False}
    request = LLMRequest(purpose="chat", messages=[LLMMessage("user", "把体育归档")], tools=[LLMTool("archive_domain", "归档领域", parameters)])
    response = SimpleNamespace(
        output_text="",
        model="m",
        usage=None,
        status="completed",
        output=[
            SimpleNamespace(type="reasoning"),
            SimpleNamespace(type="function_call", name="archive_domain", arguments='{"domain": "D6"}'),
            SimpleNamespace(type="function_call", name="broken", arguments="{not json"),
            SimpleNamespace(type="function_call", name="not_an_object", arguments="[1, 2]"),
        ],
    )
    responses = FakeResponses(response)

    result = make_provider(responses).complete(request)

    assert responses.calls[0]["tools"] == [
        {"type": "function", "name": "archive_domain", "description": "归档领域", "parameters": parameters, "strict": True}
    ]
    assert result.text == ""
    assert result.tool_calls == [LLMToolCall(name="archive_domain", arguments={"domain": "D6"})]

    only_broken = SimpleNamespace(
        output_text=" ",
        model="m",
        usage=None,
        status="completed",
        output=[SimpleNamespace(type="function_call", name="broken", arguments="{not json")],
    )
    with pytest.raises(LLMError) as raised:
        make_provider(FakeResponses(only_broken)).complete(request)
    assert raised.value.kind == "upstream"



def test_structured_output_is_sent_strictly_and_parsed_safely() -> None:
    """LP5"""
    response_format = LLMResponseFormat(
        name="verdict",
        schema={"type": "object", "additionalProperties": False, "required": ["ok"], "properties": {"ok": {"type": "boolean"}}},
    )
    responses = FakeResponses(SimpleNamespace(output_text=' {"ok": true} ', model="m", usage=None, status="completed"))
    provider = make_provider(responses)

    result = provider.complete(LLMRequest(purpose="news_filter", messages=[LLMMessage("user", "判断")], response_format=response_format))
    provider.complete(REQUEST)

    assert responses.calls[0]["text"] == {
        "format": {"type": "json_schema", "name": "verdict", "schema": response_format.schema, "strict": True}
    }
    assert "tools" not in responses.calls[0]
    assert "text" not in responses.calls[1]
    assert parse_json_object(result) == {"ok": True}

    def parse_error(text: str, truncated: bool = False) -> str:
        with pytest.raises(InvalidOutputError) as caught:
            parse_json_object(LLMResult(text=text, model="m", input_tokens=0, output_tokens=0, truncated=truncated))
        return caught.value.message

    assert parse_error('{"ok": true}', truncated=True) == TRUNCATED_MESSAGE
    assert parse_error("好的") == NOT_JSON_MESSAGE
    assert parse_error("[1, 2]") == NOT_JSON_MESSAGE

    rate_limited = LLMError("rate_limited", ERROR_MESSAGES["rate_limited"])
    fake = FakeLLMProvider(replies=[FakeReply(text='{"ok": tr', truncated=True), rate_limited])
    assert fake.complete(REQUEST).truncated is True
    with pytest.raises(LLMError) as caught:
        fake.complete(REQUEST)
    assert caught.value is rate_limited and len(fake.requests) == 2


def test_build_llm_provider_uses_a_model_per_purpose(monkeypatch: pytest.MonkeyPatch) -> None:
    """CF2"""
    for name in ("OPENAI_API_KEY", "OPENAI_MODEL", "OPENAI_FILTER_MODEL", "OPENAI_WRITER_MODEL", "NEWS_MIN_IMPORTANCE"):
        monkeypatch.delenv(name, raising=False)
    purposes = ("chat", "filter", "writer")

    separate = settings_for(
        openai_api_key=SECRET_KEY, openai_model="chat-model", openai_filter_model=" filter-model ", openai_writer_model="writer-model"
    )
    fallback = settings_for(openai_api_key=SECRET_KEY, openai_model="chat-model", openai_filter_model="  ")
    only_filter = settings_for(openai_api_key=SECRET_KEY, openai_filter_model="filter-model")

    assert [build_llm_provider(separate, purpose).model for purpose in purposes] == [  # type: ignore[union-attr]
        "chat-model",
        "filter-model",
        "writer-model",
    ]
    assert [build_llm_provider(fallback, purpose).model for purpose in purposes] == ["chat-model"] * 3  # type: ignore[union-attr]
    assert build_llm_provider(only_filter) is None and build_llm_provider(only_filter, "writer") is None
    assert build_llm_provider(only_filter, "filter").model == "filter-model"  # type: ignore[union-attr]
    assert build_llm_provider(settings_for(openai_filter_model="filter-model"), "filter") is None

    assert settings_for().news_min_importance == 5
    assert settings_for(news_min_importance=0).news_min_importance == 0
    with pytest.raises(ValidationError):
        settings_for(news_min_importance=11)
