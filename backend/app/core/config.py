"""
概览 / Overview
---------------
后端配置：从环境变量（以及仓库根目录的 .env 文件）读取运行参数，集中校验，缺失必填项时在启动阶段立即报错。
Backend settings: read runtime parameters from environment variables (and the repo-root .env file),
validate them in one place, and fail fast at startup when a required value is missing.

包含 / Contents
- REPO_ROOT_ENV_FILE：仓库根目录 .env 的绝对路径（与运行目录无关）。/ absolute path of the repo-root .env.
- Settings：配置模型（数据库连接串、测试库与 e2e 库连接串、连接超时、演示更新耗时；3a 起含大模型配置）。
  Settings: configuration model (database URLs, connect timeout, demo delay; LLM settings from 3a).
- get_settings()：读取并缓存一份 Settings，整个进程共用。
  get_settings(): build and cache a single Settings instance for the process.
"""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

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
    - llm_max_output_tokens：单次最多输出 token 数，默认 800（控制费用）。/ Output cap per call, default 800.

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
    llm_max_output_tokens: int = 800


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
