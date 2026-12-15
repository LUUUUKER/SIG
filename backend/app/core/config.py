"""
概览 / Overview
---------------
后端配置：从环境变量（以及仓库根目录的 .env 文件）读取运行参数，集中校验，缺失必填项时在启动阶段立即报错。
Backend settings: read runtime parameters from environment variables (and the repo-root .env file),
validate them in one place, and fail fast at startup when a required value is missing.

包含 / Contents
- REPO_ROOT_ENV_FILE：仓库根目录 .env 的绝对路径（与运行目录无关）。/ absolute path of the repo-root .env.
- Settings：配置模型（数据库连接串、测试库与 e2e 库连接串、连接超时、演示更新耗时；3a 起含大模型配置；
  4b-1 起含筛选 / 撰写模型与筛选门槛；4b-2 起含演示 / 真实模式）。
  Settings: configuration model (database URLs, connect timeout, demo delay; LLM settings from 3a; pipeline
  models and the filter threshold from 4b-1).
- NewsMode：demo（演示）/ live（真实）。/ demo or live.
- is_demo_mode()：当前是否为演示模式（4b-2；路由依赖，测试可替换）。/ whether demo mode is on (4b-2).
- get_settings()：读取并缓存一份 Settings，整个进程共用。
  get_settings(): build and cache a single Settings instance for the process.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

NewsMode = Literal["demo", "live"]

# backend/app/core/config.py → parents[3] 是仓库根目录 / parents[3] is the repo root.
REPO_ROOT_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    """
    运行配置 / Runtime configuration.

    字段 / Fields
    - database_url：必填。SQLAlchemy 连接串，例如 postgresql+psycopg://user:pass@localhost:5433/sig。
      Required. SQLAlchemy URL.
    - test_database_url：可选。测试库连接串；为空时测试使用同一服务器上的 sig_test 库。
      Optional test database URL; tests default to sig_test on the same server.
    - e2e_database_url：可选。集成 e2e 库连接串；为空时用同一服务器上的 sig_e2e 库（2d-2）。
      Optional integration e2e database URL; defaults to sig_e2e on the same server.
    - db_connect_timeout_seconds：连接数据库的最长等待秒数，默认 3，防止健康检查被卡住。
      Max seconds to wait when connecting, default 3.
    - demo_refresh_delay_seconds：演示采集器模拟的耗时秒数，默认 2（测试设为 0）。
      Simulated duration of the demo collector, default 2 (0 in tests).
    - openai_api_key：可选（3a）。OpenAI API key，用 SecretStr 保存，打印配置时显示为 **********；只放后端 .env。
      Optional OpenAI key kept as SecretStr (masked in reprs); backend .env only.
    - openai_model：可选（3a）。模型名，以 OpenAI 定价页为准；与 key 都填写才启用模型，否则回退演示内容。
      Optional model name; the model is used only when both it and the key are set.
    - llm_timeout_seconds：单次模型调用最长等待秒数，默认 30。/ Max seconds per LLM call, default 30.
    - llm_max_output_tokens：单次最多输出 token 数，默认 4000（4b-1 起；新模型的思考过程也计入上限，800 可能还没
      写出回答就用完）。/ Output cap per call, default 4000 (reasoning tokens count towards it).
    - openai_filter_model、openai_writer_model：可选（4b-1）。新闻筛选、撰写用的模型；不填时用 openai_model。
      Optional models for news filtering and writing; fall back to openai_model.
    - news_min_importance：筛选门槛，重要度（0–10）低于它的不发布，默认 5。/ Filter threshold, default 5.
    - news_mode：demo（默认）或 live（4b-2）。demo：更新按钮造演示文章、信息流含演示文章；live：更新按钮抓取 RSS
      并由 AI 处理、信息流不含演示文章（收藏夹里仍保留）。/ demo (default) or live: what refresh does and the feed shows.

    读取顺序 / Precedence: 环境变量 > 仓库根目录 .env（文件不存在时忽略）。
    Environment variables win over the repo-root .env (ignored when missing).
    """

    model_config = SettingsConfigDict(env_file=REPO_ROOT_ENV_FILE, extra="ignore")

    database_url: str
    test_database_url: str | None = None
    e2e_database_url: str | None = None
    db_connect_timeout_seconds: int = 3
    demo_refresh_delay_seconds: float = 2.0
    openai_api_key: SecretStr | None = None
    openai_model: str | None = None
    llm_timeout_seconds: float = 30.0
    llm_max_output_tokens: int = 4000
    openai_filter_model: str | None = None
    openai_writer_model: str | None = None
    news_min_importance: int = Field(default=5, ge=0, le=10)
    news_mode: NewsMode = "demo"


@lru_cache
def get_settings() -> Settings:
    """
    获取全局配置 / Get the process-wide settings.

    输入 / Input: 无，读取环境变量与 .env。/ none; reads the environment and .env.
    输出 / Output: Settings 实例；首次调用后缓存。/ a Settings instance, cached after the first call.
    异常 / Raises: 缺少 DATABASE_URL 时抛出 pydantic.ValidationError。
                   pydantic.ValidationError when DATABASE_URL is missing.
    """
    return Settings()


def is_demo_mode() -> bool:
    """
    是否为演示模式 / Whether demo mode is on (4b-2).
    输出 / Output: NEWS_MODE 为 demo → True。信息流与对话据此决定是否包含演示文章；作为路由依赖，测试可替换。
                   True when NEWS_MODE is demo; a route dependency that tests can override.
    """
    return get_settings().news_mode == "demo"
