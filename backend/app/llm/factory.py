"""
概览 / Overview
---------------
按配置构建模型供应商（阶段 3a）：OPENAI_API_KEY 与 OPENAI_MODEL 都填写（去空白后非空）才返回 OpenAIProvider，
否则返回 None——调用方据此回退到演示内容，并明确标注"尚未连接模型"。
Builds the configured provider: an OpenAIProvider only when both OPENAI_API_KEY and OPENAI_MODEL are set
(non-blank); otherwise None, so callers fall back to clearly labelled demo content.

包含 / Contents
- build_llm_provider(settings)：纯构建，测试可传入任意 Settings。/ pure builder for any Settings.
- get_llm_provider()：用全局配置构建并缓存（路由依赖用）。/ cached, from the global settings.
"""

from functools import lru_cache

from app.core.config import Settings, get_settings
from app.llm.openai_provider import OpenAIProvider
from app.llm.provider import LLMProvider


def build_llm_provider(settings: Settings) -> LLMProvider | None:
    """
    构建供应商 / Build the provider.
    输入 / Input: settings。
    输出 / Output: 密钥与模型名都有 → OpenAIProvider；否则 None。/ OpenAIProvider or None.
    """
    api_key = settings.openai_api_key.get_secret_value().strip() if settings.openai_api_key else ""
    model = (settings.openai_model or "").strip()
    if api_key == "" or model == "":
        return None
    return OpenAIProvider(
        api_key=api_key,
        model=model,
        timeout_seconds=settings.llm_timeout_seconds,
        max_output_tokens=settings.llm_max_output_tokens,
    )


@lru_cache
def get_llm_provider() -> LLMProvider | None:
    """全局供应商（进程内只构建一次）/ The process-wide provider, built once."""
    return build_llm_provider(get_settings())
