"""
概览 / Overview
---------------
集成 e2e 后端入口的测试（不连接数据库）。
Tests for the integration e2e backend entry (no database connection).

包含 / Contents
- test_e2e_url_defaults_to_sig_e2e (PE1a)：未配置 E2E_DATABASE_URL 时，沿用 DATABASE_URL 并把库名换成 sig_e2e。
- test_e2e_url_prefers_explicit_setting (PE1b)：配置了 E2E_DATABASE_URL 就用它。
- test_recreate_refuses_non_disposable_database (PE2)：库名不以 _test / _e2e 结尾时拒绝重建，且在连接前就拒绝。
"""

from collections.abc import Iterator

import pytest
from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.db.admin import recreate_database
from app.scripts.e2e_backend import resolve_e2e_database_url

DEV_DATABASE_URL = "postgresql+psycopg://sig:secret@localhost:5433/sig"


@pytest.fixture
def fresh_settings(monkeypatch: pytest.MonkeyPatch) -> Iterator[pytest.MonkeyPatch]:
    """每个用例前后清空配置缓存，让环境变量生效 / Clear cached settings around each test."""
    monkeypatch.setenv("DATABASE_URL", DEV_DATABASE_URL)
    monkeypatch.delenv("E2E_DATABASE_URL", raising=False)
    get_settings.cache_clear()
    yield monkeypatch
    get_settings.cache_clear()


def test_e2e_url_defaults_to_sig_e2e(fresh_settings: pytest.MonkeyPatch) -> None:
    """PE1a：默认库名 sig_e2e，其余连接信息不变。/ Defaults to sig_e2e on the same server."""
    url = resolve_e2e_database_url()

    assert url.database == "sig_e2e"
    assert url.host == "localhost"
    assert url.port == 5433


def test_e2e_url_prefers_explicit_setting(fresh_settings: pytest.MonkeyPatch) -> None:
    """PE1b：显式配置优先。/ The explicit setting wins."""
    fresh_settings.setenv("E2E_DATABASE_URL", "postgresql+psycopg://sig:secret@db:5432/custom_e2e")
    get_settings.cache_clear()

    assert resolve_e2e_database_url().database == "custom_e2e"


def test_recreate_refuses_non_disposable_database() -> None:
    """PE2：开发库名被拒绝（端口 1 不可连，若真去连接会得到连接错误而不是 ValueError）。"""
    with pytest.raises(ValueError, match="non-disposable"):
        recreate_database(make_url("postgresql+psycopg://sig:secret@127.0.0.1:1/sig"))
