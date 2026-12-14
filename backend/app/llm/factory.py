"""
概览 / Overview
---------------
按配置构建模型供应商（阶段 3a）：OPENAI_API_KEY 与 OPENAI_MODEL 都填写（去空白后非空）才返回 OpenAIProvider，
否则返回 None——调用方据此回退到演示内容，并明确标注"尚未连接模型"。
Builds the configured provider: an OpenAIProvider only when both OPENAI_API_KEY and OPENAI_MODEL are set
(non-blank); otherwise None, so callers fall back to clearly labelled demo content.
4b-1：按用途选模型——chat 用 OPENAI_MODEL；filter（新闻筛选）、writer（新闻撰写）用各自的配置，没填时用 OPENAI_MODEL。
Per-purpose models (4b-1): filter and writer use their own settings and fall back to OPENAI_MODEL.

包含 / Contents
- LLMPurpose：chat / filter / writer。
- model_for(settings, purpose)：该用途的模型名（去空白，可能为空）。/ the model name for a purpose.
- build_llm_provider(settings, purpose="chat")：纯构建，测试可传入任意 Settings。/ pure builder for any Settings.
- get_llm_provider()：用全局配置构建并缓存（路由依赖用）。/ cached, from the global settings.
"""

from functools import lru_cache
from typing import Literal

from app.core.config import Settings, get_settings
from app.llm.openai_provider import OpenAIProvider
from app.llm.provider import LLMProvider


LLMPurpose = Literal["chat", "filter", "writer"]


def model_for(settings: Settings, purpose: LLMPurpose) -> str:
    """
    该用途的模型名 / The model name for a purpose.
    输出 / Output: filter / writer 先用各自的配置，为空时用 openai_model；chat 直接用 openai_model。去空白，可能为空。
                   The purpose-specific model, else openai_model; stripped, possibly empty.
    """
    specific = {"chat": None, "filter": settings.openai_filter_model, "writer": settings.openai_writer_model}[purpose]
    return (specific or "").strip() or (settings.openai_model or "").strip()


def build_llm_provider(settings: Settings, purpose: LLMPurpose = "chat") -> LLMProvider | None:
    """
    构建供应商 / Build the provider.
    输入 / Input: settings、purpose（默认 chat）。
    输出 / Output: 密钥与该用途的模型名都有 → OpenAIProvider；否则 None。/ OpenAIProvider or None.
    """
    api_key = settings.openai_api_key.get_secret_value().strip() if settings.openai_api_key else ""
    model = model_for(settings, purpose)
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
    """全局聊天供应商（进程内只构建一次）/ The process-wide chat provider, built once."""
    return build_llm_provider(get_settings())
