"""
概览 / Overview
---------------
OpenAI 实现（阶段 3a）：用官方 Python SDK 的 Responses API（client.responses.create）。system 消息合并为
instructions，其余消息按顺序作为 input；从返回中读出文本与 token 用量。3c-1 起支持工具：以严格模式
（strict）传入函数工具，从返回的 output 中读出 function_call（参数不是 JSON 对象的调用丢弃）。4b-1 起支持结构化输出：
response_format 以 text.format（json_schema，strict）发送。SDK 的各类异常统一转换为 LLMError，
说明文字不包含密钥或 SDK 原始报错（原始报错可能带有部分密钥）。client 可以注入，测试不联网。
OpenAI implementation via the official SDK's Responses API. System messages become `instructions`, the
rest are sent in order as `input`; text and token usage are read from the response. SDK exceptions map
to LLMError with messages that never include keys or raw SDK errors. The client is injectable, so tests
stay offline.

包含 / Contents
- ERROR_MESSAGES：各失败类型给用户看的说明。/ user-facing text per failure kind.
- OpenAIProvider(api_key, model, timeout_seconds, max_output_tokens, client=None)：complete(request)。
- 内部 / Internal: to_llm_error(error)、split_messages(messages)、to_openai_tool(tool)、to_text_format(response_format)、
  read_tool_calls(response)。
"""

import json
from typing import Any

import openai

from app.llm.provider import (
    LLMError,
    LLMErrorKind,
    LLMMessage,
    LLMRequest,
    LLMResponseFormat,
    LLMResult,
    LLMTool,
    LLMToolCall,
)

PROVIDER_NAME = "openai"
# 4a 起由 2 改为 1：最坏 30 秒 × 2 次，短于前端等待模型的 75 秒，避免界面已报超时、后端仍在重试计费。
# 1 since 4a: at worst 2 × 30 s, under the frontend's 75 s wait, so no billed retries after the UI gave up.
DEFAULT_MAX_RETRIES = 1

ERROR_MESSAGES: dict[LLMErrorKind, str] = {
    "not_configured": "尚未配置模型：请在后端 .env 中填写 OPENAI_API_KEY 与 OPENAI_MODEL",
    "timeout": "模型响应超时，请重试",
    "rate_limited": "模型调用过于频繁或额度不足，请稍后再试",
    "auth": "OpenAI API key 无效或没有权限，请检查后端 .env 中的配置",
    "upstream": "模型服务暂时不可用，请稍后再试",
}


def to_llm_error(error: Exception) -> LLMError:
    """
    SDK 异常 → LLMError / Map an SDK exception to LLMError.
    规则 / Rules（先判断子类）: 超时 → timeout；429 → rate_limited；401 / 403 → auth；其余 → upstream。
    """
    kind: LLMErrorKind
    if isinstance(error, openai.APITimeoutError):
        kind = "timeout"
    elif isinstance(error, openai.RateLimitError):
        kind = "rate_limited"
    elif isinstance(error, (openai.AuthenticationError, openai.PermissionDeniedError)):
        kind = "auth"
    else:
        kind = "upstream"
    return LLMError(kind, ERROR_MESSAGES[kind])


def split_messages(messages: list[LLMMessage]) -> tuple[str | None, list[dict[str, str]]]:
    """
    拆分消息 / Split messages.
    输出 / Output: (instructions, input)——全部 system 消息用空行连接为 instructions（没有则 None）；
                   其余消息按顺序转为 {role, content}。/ joined system text and the ordered rest.
    """
    system_parts = [message.content for message in messages if message.role == "system"]
    conversation = [{"role": message.role, "content": message.content} for message in messages if message.role != "system"]
    return ("\n\n".join(system_parts) if system_parts else None), conversation


def to_openai_tool(tool: LLMTool) -> dict[str, Any]:
    """工具 → Responses API 的函数工具（严格模式）/ A strict function tool for the Responses API."""
    return {
        "type": "function",
        "name": tool.name,
        "description": tool.description,
        "parameters": tool.parameters,
        "strict": True,
    }


def to_text_format(response_format: LLMResponseFormat) -> dict[str, Any]:
    """结构化输出 → Responses API 的 text 参数（严格模式）/ The strict `text` argument for structured output (4b-1)."""
    return {
        "format": {
            "type": "json_schema",
            "name": response_format.name,
            "schema": response_format.schema,
            "strict": True,
        }
    }


def read_tool_calls(response: Any) -> list[LLMToolCall]:
    """
    读出工具调用 / Read tool calls.
    输入 / Input: response（SDK 返回对象）。
    输出 / Output: output 中 type 为 function_call 的项，按顺序转为 LLMToolCall；arguments 不是 JSON 对象的丢弃。
                   function_call items in order; ones whose arguments are not a JSON object are dropped.
    """
    tool_calls: list[LLMToolCall] = []
    for item in getattr(response, "output", None) or []:
        if getattr(item, "type", None) != "function_call":
            continue
        try:
            arguments = json.loads(getattr(item, "arguments", "") or "")
        except json.JSONDecodeError:
            continue
        if isinstance(arguments, dict):
            tool_calls.append(LLMToolCall(name=getattr(item, "name", ""), arguments=arguments))
    return tool_calls


class OpenAIProvider:
    """
    OpenAI 供应商 / OpenAI provider.
    输入 / Input: api_key、model、timeout_seconds、max_output_tokens（默认上限）、client（测试注入，缺省时创建 SDK 客户端）。
    """

    name = PROVIDER_NAME

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout_seconds: float,
        max_output_tokens: int,
        client: Any | None = None,
    ) -> None:
        self.model = model
        self._max_output_tokens = max_output_tokens
        self._client = client or openai.OpenAI(
            api_key=api_key, timeout=timeout_seconds, max_retries=DEFAULT_MAX_RETRIES
        )

    def __repr__(self) -> str:
        """不在任何输出中显示密钥 / Never show the key in reprs."""
        return f"OpenAIProvider(model={self.model!r})"

    def complete(self, request: LLMRequest) -> LLMResult:
        """
        调用模型 / Call the model.
        步骤 / Steps
        1. 拆分消息为 instructions 与 input；确定输出上限（请求优先，否则默认）；有工具时附上（严格模式）；
           有 response_format 时附上 text.format（4b-1）。Build the call with strict tools / structured output.
        2. 调用 client.responses.create；SDK 异常 → LLMError。/ Call; map SDK errors.
        3. 读出 output_text 与工具调用；两者都没有 → upstream 错误。/ Read text and tool calls; neither → upstream error.
        4. 读出 usage（缺失按 0）与是否因长度截断（status = incomplete）。/ Read usage and truncation.
        """
        instructions, conversation = split_messages(request.messages)  # 步骤 1 / Step 1
        arguments: dict[str, Any] = {
            "model": self.model,
            "input": conversation,
            "max_output_tokens": request.max_output_tokens or self._max_output_tokens,
        }
        if instructions is not None:
            arguments["instructions"] = instructions
        if request.tools:
            arguments["tools"] = [to_openai_tool(tool) for tool in request.tools]
        if request.response_format is not None:
            arguments["text"] = to_text_format(request.response_format)
        try:
            response = self._client.responses.create(**arguments)  # 步骤 2 / Step 2
        except openai.OpenAIError as error:
            raise to_llm_error(error) from None
        text = (getattr(response, "output_text", "") or "").strip()  # 步骤 3 / Step 3
        tool_calls = read_tool_calls(response)
        if text == "" and not tool_calls:
            raise LLMError("upstream", "模型没有返回内容，请重试")
        usage = getattr(response, "usage", None)  # 步骤 4 / Step 4
        return LLMResult(
            text=text,
            model=getattr(response, "model", None) or self.model,
            input_tokens=(getattr(usage, "input_tokens", None) or 0) if usage is not None else 0,
            output_tokens=(getattr(usage, "output_tokens", None) or 0) if usage is not None else 0,
            truncated=getattr(response, "status", None) == "incomplete",
            tool_calls=tool_calls,
        )
