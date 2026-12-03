"""
概览 / Overview
---------------
测试用假模型（阶段 3a）：按顺序返回预设回复（用完后重复最后一条），或总是抛出预设的 LLMError；记录收到的每个请求，
方便断言提示词。不联网、不产生费用。
A fake LLM for tests: returns canned replies in order (repeating the last one) or always raises a preset
LLMError, and records every request so tests can assert on prompts. Offline and free.

包含 / Contents
- FakeLLMProvider(replies=None, error=None, model="fake-model", input_tokens=10, output_tokens=5)。
"""

from app.llm.provider import LLMError, LLMRequest, LLMResult


class FakeLLMProvider:
    """
    假模型 / Fake provider.
    输入 / Input: replies（预设回复，默认 ["假回复"]）、error（设置后每次都抛出）、model、每次报告的 token 数。
    属性 / Attributes: requests —— 收到的请求列表。/ the requests received.
    """

    name = "fake"

    def __init__(
        self,
        replies: list[str] | None = None,
        error: LLMError | None = None,
        model: str = "fake-model",
        input_tokens: int = 10,
        output_tokens: int = 5,
    ) -> None:
        self.model = model
        self.requests: list[LLMRequest] = []
        self._replies = list(replies) if replies else ["假回复"]
        self._error = error
        self._input_tokens = input_tokens
        self._output_tokens = output_tokens
        self._next_index = 0

    def complete(self, request: LLMRequest) -> LLMResult:
        """
        假调用 / Fake call.
        步骤 / Steps: 1. 记录请求。2. 有预设错误 → 抛出。3. 返回下一条预设回复（用完重复最后一条）。
        """
        self.requests.append(request)  # 步骤 1 / Step 1
        if self._error is not None:
            raise self._error  # 步骤 2 / Step 2
        text = self._replies[min(self._next_index, len(self._replies) - 1)]  # 步骤 3 / Step 3
        self._next_index += 1
        return LLMResult(
            text=text, model=self.model, input_tokens=self._input_tokens, output_tokens=self._output_tokens
        )
