"""
概览 / Overview
---------------
后台更新测试 RF1–RF7：发起与完成、不重复发起、失败回滚、查询与校验、演示采集器、启动修复、lifespan 调用。
RF8（4b-2）：采集器跟随 NEWS_MODE（演示 / 真实，真实模式按用途选模型）；真实模式没配模型 → 503、不建更新记录；
流水线中途停下 → 更新记录为 failed 并带原因。
Refresh tests RF1–RF7. TestClient runs background tasks before the request call returns, so the
final status can be asserted right after POST.
"""

from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import app.main as main_module
from app.core.config import Settings
from app.core.errors import ModelUnavailableError
from app.demo.collector import DemoCollector
from app.main import create_app
from app.models import Article, Domain, RefreshRun
from app.services import refresh as refresh_service
from app.services.live_collector import LiveCollector, PipelineStoppedError
from app.services.refresh import INTERRUPTED_MESSAGE, LIVE_MODE_NEEDS_MODEL_MESSAGE, get_collector, recover_interrupted_runs
from tests.api.conftest import FIXED_NOW


def _count(session: Session, model: type) -> int:
    """行数 / Row count."""
    return session.scalar(select(func.count()).select_from(model)) or 0


def test_refresh_runs_and_feeds_new_articles(client: TestClient) -> None:
    """RF1：202 running → 后台完成后 succeeded、新增 3 条；信息流 lastRunAt 与新文章随之更新。"""
    started = client.post("/api/refresh-runs", json={"trigger": "auto"})
    assert started.status_code == 202
    assert started.json()["status"] == "running" and started.json()["triggeredBy"] == "auto"

    finished = client.get(f"/api/refresh-runs/{started.json()['id']}").json()
    assert finished["status"] == "succeeded"
    assert finished["newArticleCount"] == 3
    assert datetime.fromisoformat(finished["finishedAt"]) == FIXED_NOW

    feed = client.get("/api/feed").json()
    assert datetime.fromisoformat(feed["lastRunAt"]) == FIXED_NOW
    new_ids = [article["id"] for article in feed["articles"] if article["id"].startswith("refresh-")]
    assert len(new_ids) == 3


def test_existing_running_run_is_returned(client: TestClient, seeded_session: Session) -> None:
    """RF2：已有 running 时再发起 → 200 返回同一条，不新建。"""
    running = RefreshRun(status="running", triggered_by="auto", started_at=FIXED_NOW)
    seeded_session.add(running)
    seeded_session.flush()

    response = client.post("/api/refresh-runs")
    assert response.status_code == 200
    assert response.json()["id"] == str(running.id)
    assert _count(seeded_session, RefreshRun) == 1


class FailingCollector:
    """先写入一篇文章再报错，用来验证回滚 / Writes one article, then fails."""

    def collect(self, session: Session, now: datetime) -> int:
        DemoCollector(delay_seconds=0).collect(session, now)
        raise RuntimeError("来源暂时不可用")


def test_failed_refresh_rolls_back(client: TestClient, seeded_session: Session) -> None:
    """RF3：采集器报错 → failed 并带原因；部分写入被回滚；lastRunAt 不变。"""
    client.app.dependency_overrides[get_collector] = lambda: FailingCollector()
    articles_before = _count(seeded_session, Article)

    run_id = client.post("/api/refresh-runs").json()["id"]
    failed = client.get(f"/api/refresh-runs/{run_id}").json()

    assert failed["status"] == "failed"
    assert failed["errorMessage"] == "来源暂时不可用"
    assert _count(seeded_session, Article) == articles_before
    assert client.get("/api/feed").json()["lastRunAt"] is None


def test_refresh_lookup_and_validation(client: TestClient) -> None:
    """RF4：不存在 404；非 UUID 422；trigger 非法 422。"""
    assert client.get("/api/refresh-runs/00000000-0000-0000-0000-000000000000").status_code == 404
    assert client.get("/api/refresh-runs/abc").status_code == 422
    assert client.post("/api/refresh-runs", json={"trigger": "cron"}).status_code == 422


def test_demo_collector_adds_fresh_items(seeded_session: Session) -> None:
    """RF5：连续两次各新增 3 条、ID 不重复；归档"影视"后只新增 2 条。"""
    collector = DemoCollector(delay_seconds=0)
    assert collector.collect(seeded_session, FIXED_NOW) == 3
    assert collector.collect(seeded_session, FIXED_NOW) == 3
    refresh_ids = list(seeded_session.scalars(select(Article.id).where(Article.id.like("refresh-%"))))
    assert len(refresh_ids) == len(set(refresh_ids)) == 6

    seeded_session.scalar(select(Domain).where(Domain.slug == "film")).archived_at = FIXED_NOW
    assert collector.collect(seeded_session, FIXED_NOW) == 2


def test_recover_interrupted_runs(db_session: Session) -> None:
    """RF6：running → failed 并写原因；其他记录不变；返回修复条数。"""
    stale = RefreshRun(status="running", triggered_by="auto", started_at=FIXED_NOW)
    done = RefreshRun(status="succeeded", triggered_by="manual", started_at=FIXED_NOW, finished_at=FIXED_NOW)
    db_session.add_all([stale, done])
    db_session.flush()

    assert recover_interrupted_runs(db_session, FIXED_NOW) == 1
    db_session.expire_all()
    assert (stale.status, stale.error_message) == ("failed", INTERRUPTED_MESSAGE)
    assert done.status == "succeeded"


def test_startup_calls_recovery(monkeypatch: pytest.MonkeyPatch) -> None:
    """RF7：应用启动（进入 lifespan）时调用一次启动修复。"""
    calls: list[bool] = []
    monkeypatch.setattr(main_module, "recover_on_startup", lambda: calls.append(True))

    with TestClient(create_app()):
        pass

    assert calls == [True]


def test_collector_follows_news_mode(client: TestClient, seeded_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    """RF8"""
    for name in ("OPENAI_API_KEY", "OPENAI_MODEL", "OPENAI_FILTER_MODEL", "OPENAI_WRITER_MODEL", "NEWS_MODE"):
        monkeypatch.delenv(name, raising=False)

    def use_settings(**overrides: object) -> None:
        settings = Settings(_env_file=None, database_url="postgresql+psycopg://sig:secret@db:5432/sig", **overrides)
        monkeypatch.setattr(refresh_service, "get_settings", lambda: settings)

    use_settings()
    assert isinstance(get_collector(), DemoCollector)

    use_settings(news_mode="live", openai_api_key="sk-test", openai_model="writer-model", openai_filter_model="filter-model")
    live = get_collector()
    assert isinstance(live, LiveCollector)
    assert (live.filter_provider.model, live.writer_provider.model, live.min_importance) == ("filter-model", "writer-model", 5)

    use_settings(news_mode="live")
    with pytest.raises(ModelUnavailableError):
        get_collector()
    client.app.dependency_overrides.pop(get_collector)  # type: ignore[attr-defined]
    runs_before = _count(seeded_session, RefreshRun)
    response = client.post("/api/refresh-runs")
    assert response.status_code == 503
    assert response.json() == {
        "error": {"code": "model_unavailable", "message": LIVE_MODE_NEEDS_MODEL_MESSAGE, "details": [{"kind": "not_configured"}]}
    }
    assert _count(seeded_session, RefreshRun) == runs_before

    class StoppedCollector:
        def collect(self, session: Session, now: datetime) -> int:
            raise PipelineStoppedError("额度不足；已发布 2 篇，其余下次继续")

    client.app.dependency_overrides[get_collector] = lambda: StoppedCollector()  # type: ignore[attr-defined]
    run_id = client.post("/api/refresh-runs").json()["id"]
    stopped = client.get(f"/api/refresh-runs/{run_id}").json()
    assert (stopped["status"], stopped["errorMessage"]) == ("failed", "额度不足；已发布 2 篇，其余下次继续")
