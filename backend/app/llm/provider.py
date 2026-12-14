"""
概览 / Overview
---------------
大模型调用的统一接口与数据结构（阶段 3a）。业务代码只通过 LLMProvider.complete 调用模型，换供应商时只需新增实现。
所有失败都转换成 LLMError（带 kind），错误说明是给用户看的中文，不包含密钥或供应商的原始报错。
The single LLM contract and its data types. Business code calls models only through
LLMProvider.complete, so switching vendors means adding an implementation. Every failure becomes an
LLMError with a kind; its message is user-facing Chinese and never contains keys or raw vendor errors.

包含 / Contents
- LLMRole、LLMMessage：一条消息（system / user / assistant）。/ one message.
- LLMTool、LLMToolCall：可供模型调用的工具（名称、说明、JSON Schema 参数）与模型的一次工具调用（3c-1）。
  A tool the model may call and one call it made (3c-1).
- LLMResponseFormat：要求模型按 JSON Schema 回答（结构化输出，4b-1）。/ structured output schema (4b-1).
- LLMRequest：一次调用的用途、消息、最大输出 token 数、可用工具与回答格式。/ purpose, messages, cap, tools, format.
- LLMResult：回复文本、实际模型名、输入 / 输出 token 数、是否因长度上限被截断、工具调用。/ the reply and usage.
- LLMErrorKind、LLMError：失败类型与异常。/ failure kinds and the exception.
- LLMProvider（Protocol）：name、model、complete(request)。/ the contract.
- InvalidOutputError、parse_json_object(result)：读出结构化回答；被截断或不是 JSON 对象 → InvalidOutputError（4b-1）。
  Read a structured reply; truncated or non-object replies raise InvalidOutputError (4b-1).

两种失败的区别 / Two kinds of failure
- LLMError：模型服务本身出了问题（超时、额度、密钥……），换哪条内容都一样会失败。/ the service failed.
- InvalidOutputError：服务正常，但这一次的回答不能用；只影响这一条内容。/ only this reply is unusable.
"""

import json
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

LLMRole = Literal["system", "user", "assistant"]
LLMErrorKind = Literal["not_configured", "timeout", "rate_limited", "auth", "upstream"]


@dataclass(frozen=True)
class LLMMessage:
    """一条消息 / One message."""

    role: LLMRole
    content: str


@dataclass(frozen=True)
class LLMTool:
    """
    工具 / A tool the model may call (3c-1).
    字段 / Fields: name、description（给模型看的用途说明）、parameters（JSON Schema；严格模式下所有属性都必填、
    不允许额外属性，可省略的字段用 null 类型表示）。/ strict JSON Schema: every property required, nullable for optional.
    """

    name: str
    description: str
    parameters: dict[str, Any]


@dataclass(frozen=True)
class LLMToolCall:
    """模型的一次工具调用 / One tool call made by the model: tool name and parsed JSON arguments."""

    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class LLMResponseFormat:
    """
    结构化输出 / Structured output (4b-1).
    字段 / Fields: name（格式名，字母数字与下划线）、schema（严格模式 JSON Schema：所有属性必填、不允许额外属性）。
    A format name and a strict JSON Schema the reply must follow.
    """

    name: str
    schema: dict[str, Any]


@dataclass(frozen=True)
class LLMRequest:
    """
    一次调用 / One call.

    字段 / Fields
    - purpose：用途标签，写进用量记录，例如 chat、analysis。/ usage label, e.g. chat.
    - messages：按顺序的消息；system 消息作为指令。/ ordered messages; system ones are instructions.
    - max_output_tokens：本次最多输出多少 token；None 用实现的默认值。/ output cap; None = default.
    - tools：模型可调用的工具；为空时不提供工具（3c-1）。/ tools offered to the model (3c-1).
    - response_format：要求按 JSON Schema 回答；None 为自由文本（4b-1）。/ structured output, None = free text.
    """

    purpose: str
    messages: list[LLMMessage] = field(default_factory=list)
    max_output_tokens: int | None = None
    tools: list[LLMTool] = field(default_factory=list)
    response_format: LLMResponseFormat | None = None


@dataclass(frozen=True)
class LLMResult:
    """
    调用结果 / Call result.

    字段 / Fields
    - text：回复文本；有工具调用时可以为空，否则非空。/ reply text; may be empty only when there are tool calls.
    - model：供应商返回的实际模型名。/ the model the vendor reports.
    - input_tokens、output_tokens：用量；供应商没返回时为 0。/ usage, 0 when missing.
    - truncated：是否因为输出上限被截断。/ cut off by the output cap.
    - tool_calls：模型发起的工具调用，按出现顺序（3c-1）。/ tool calls in order (3c-1).
    """

    text: str
    model: str
    input_tokens: int
    output_tokens: int
    truncated: bool = False
    tool_calls: list[LLMToolCall] = field(default_factory=list)


class LLMError(Exception):
    """
    模型调用失败 / LLM call failed.
    属性 / Attributes: kind —— 失败类型；message —— 给用户看的说明。/ failure kind and user-facing text.
    """

    def __init__(self, kind: LLMErrorKind, message: str) -> None:
        super().__init__(message)
        self.kind: LLMErrorKind = kind
        self.message = message


class LLMProvider(Protocol):
    """
    模型供应商接口 / LLM provider contract.
    属性 / Attributes: name —— 供应商名（如 openai）；model —— 配置的模型名。/ vendor and configured model.
    """

    name: str
    model: str

    def complete(self, request: LLMRequest) -> LLMResult:
        """发送请求并返回结果；失败抛 LLMError。/ Send the request; raise LLMError on failure."""
        ...


class InvalidOutputError(Exception):
    """
    这一次的回答不能用 / This reply is unusable (4b-1).
    属性 / Attributes: message —— 中文原因，会记到原始条目上。/ Chinese reason, stored on the raw item.
    """

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


TRUNCATED_MESSAGE = "模型回答被截断（超过输出上限）"
NOT_JSON_MESSAGE = "模型回答不是有效的 JSON"


def parse_json_object(result: LLMResult) -> dict[str, Any]:
    """
    读出结构化回答 / Read a structured reply.
    输入 / Input: result（请求时带了 response_format）。
    输出 / Output: 解析后的 JSON 对象。/ the parsed JSON object.
    异常 / Raises: InvalidOutputError——被截断（不完整的 JSON 不可信）、不是 JSON、或不是对象。
                   truncated, not JSON, or not an object.
    步骤 / Steps: 1. 被截断 → 报错。2. 解析 JSON，必须是对象。
    """
    if result.truncated:  # 步骤 1 / Step 1
        raise InvalidOutputError(TRUNCATED_MESSAGE)
    try:  # 步骤 2 / Step 2
        parsed = json.loads(result.text)
    except json.JSONDecodeError:
        raise InvalidOutputError(NOT_JSON_MESSAGE) from None
    if not isinstance(parsed, dict):
        raise InvalidOutputError(NOT_JSON_MESSAGE)
    return parsed
