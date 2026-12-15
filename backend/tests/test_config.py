"""
概览 / Overview
---------------
配置读取测试。/ Settings loading tests.

包含 / Contents
- test_settings_reads_database_url_from_env (B3)：从环境变量读到 DATABASE_URL，超时用默认值。
  DATABASE_URL is read from the environment; timeout falls back to its default.
- test_settings_requires_database_url (B4)：环境变量与 .env 都没有 DATABASE_URL 时立即抛 ValidationError。
  Missing DATABASE_URL (in both the environment and .env) raises ValidationError immediately.
- test_news_mode_defaults_to_demo (CF3，4b-2)：NEWS_MODE 默认 demo，可设 live，其他值报错；is_demo_mode 跟随配置。
  NEWS_MODE defaults to demo, accepts live, rejects anything else; is_demo_mode follows it.
"""

import pytest
from pydantic import ValidationError

from app.core import config
from app.core.config import Settings, is_demo_mode

EXAMPLE_DATABASE_URL = "postgresql+psycopg://sig:secret@db:5432/sig"


def test_settings_reads_database_url_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """B3：环境变量里的连接串被正确读取。/ The URL from the environment is loaded."""
    monkeypatch.setenv("DATABASE_URL", EXAMPLE_DATABASE_URL)
    monkeypatch.delenv("DB_CONNECT_TIMEOUT_SECONDS", raising=False)

    settings = Settings()

    assert settings.database_url == EXAMPLE_DATABASE_URL
    assert settings.db_connect_timeout_seconds == 3


def test_settings_requires_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    """B4：没有 DATABASE_URL 时启动即报错。/ No DATABASE_URL → fail fast."""
    monkeypatch.delenv("DATABASE_URL", raising=False)

    # 不读取仓库根目录 .env，模拟"环境里完全没有配置"。/ Skip the repo .env to simulate no config at all.
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_news_mode_defaults_to_demo(monkeypatch: pytest.MonkeyPatch) -> None:
    """CF3：默认演示模式；live 可用；其他值报错；is_demo_mode 跟随配置。/ Demo by default; live accepted."""
    monkeypatch.delenv("NEWS_MODE", raising=False)
    demo = Settings(_env_file=None, database_url=EXAMPLE_DATABASE_URL)
    live = Settings(_env_file=None, database_url=EXAMPLE_DATABASE_URL, news_mode="live")

    assert demo.news_mode == "demo" and live.news_mode == "live"
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url=EXAMPLE_DATABASE_URL, news_mode="real")

    monkeypatch.setattr(config, "get_settings", lambda: demo)
    assert is_demo_mode() is True
    monkeypatch.setattr(config, "get_settings", lambda: live)
    assert is_demo_mode() is False
