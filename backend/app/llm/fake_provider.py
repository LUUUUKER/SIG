"""
概览 / Overview
---------------
测试用假模型（阶段 3a）：按顺序返回预设回复（用完后重复最后一条），或总是抛出预设的 LLMError；记录收到的每个请求，
方便断言提示词。不联网、不产生费用。
A fake LLM for tests: returns canned replies in order (repeating the last one) or always raises a preset
LLMError, and records every request so tests can assert on prompts. Offline and free.
3c-1：预设回复也可以是 FakeReply(text, tool_calls)，用来模拟模型的工具调用。/ replies may carry tool calls.
4b-1：FakeReply 可设 truncated=True，模拟回答因输出上限被截断；预设回复也可以是 LLMError，轮到它时抛出（模拟"先成功、
后出错"）。/ replies may be truncated, or be an LLMError raised in its turn.

包含 / Contents
- FakeReply(text="", tool_calls=[], truncated=False)：带工具调用（3c-1）或被截断（4b-1）的预设回复。
- FakeLLMProvider(replies=None, error=None, model="fake-model", input_tokens=10, output_tokens=5)：
  replies 的每一项是 str、FakeReply 或 LLMError。/ each reply is a str, FakeReply or LLMError.
"""

from dataclasses import dataclass, field

from app.llm.provider import LLMError, LLMRequest, LLMResult, LLMToolCall


@dataclass(frozen=True)
class FakeReply:
    """带工具调用或被截断的预设回复 / A canned reply that may include tool calls or be truncated."""

    text: str = ""
    tool_calls: list[LLMToolCall] = field(default_factory=list)
    truncated: bool = False


class FakeLLMProvider:
    """
    假模型 / Fake provider.
    输入 / Input: replies（预设回复：字符串、FakeReply 或 LLMError，默认 ["假回复"]）、error（设置后每次都抛出）、model、
    每次报告的 token 数。/ canned replies (str or FakeReply), a preset error, model and token counts.
    属性 / Attributes: requests —— 收到的请求列表。/ the requests received.
    """

    name = "fake"

    def __init__(
        self,
        replies: list[str | FakeReply | LLMError] | None = None,
        error: LLMError | None = None,
        model: str = "fake-model",
        input_tokens: int = 10,
        output_tokens: int = 5,
    ) -> None:
        self.model = model
        self.requests: list[LLMRequest] = []
        self._replies: list[str | FakeReply | LLMError] = list(replies) if replies else ["假回复"]
        self._error = error
        self._input_tokens = input_tokens
        self._output_tokens = output_tokens
        self._next_index = 0

    def complete(self, request: LLMRequest) -> LLMResult:
        """
        假调用 / Fake call.
        步骤 / Steps: 1. 记录请求。2. 有预设错误 → 抛出。3. 取下一条预设回复（用完重复最后一条）；是 LLMError → 抛出，
        否则返回。/ Take the next reply; raise it when it is an LLMError.
        """
        self.requests.append(request)  # 步骤 1 / Step 1
        if self._error is not None:
            raise self._error  # 步骤 2 / Step 2
        reply = self._replies[min(self._next_index, len(self._replies) - 1)]  # 步骤 3 / Step 3
        self._next_index += 1
        if isinstance(reply, LLMError):
            raise reply
        fake_reply = reply if isinstance(reply, FakeReply) else FakeReply(text=reply)
        return LLMResult(
            text=fake_reply.text,
            model=self.model,
            input_tokens=self._input_tokens,
            output_tokens=self._output_tokens,
            truncated=fake_reply.truncated,
            tool_calls=list(fake_reply.tool_calls),
        )
