"""
概览 / Overview
---------------
后台更新接口。/ Background refresh routes.

包含 / Contents
- POST /api/refresh-runs：{trigger?}；新建 → 202 并加入后台任务；已有进行中的 → 200 返回它，不重复发起。
  New run → 202 plus a background task; an existing running run → 200, nothing new started.
- GET  /api/refresh-runs/{run_id}：查询状态（前端轮询）；不存在 404；非 UUID 422。
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Body, Depends, Response, status

from app.api.deps import DbSession, Now
from app.core.clock import Clock, get_clock
from app.schemas.refresh import RefreshRunCreate, RefreshRunOut
from app.services import refresh as refresh_service
from app.services.refresh import Collector, SessionScope, get_collector, get_session_scope

router = APIRouter(prefix="/api/refresh-runs", tags=["refresh"])


@router.post("", response_model=RefreshRunOut, status_code=status.HTTP_202_ACCEPTED)
def start_refresh(
    response: Response,
    background_tasks: BackgroundTasks,
    session: DbSession,
    now: Now,
    collector: Annotated[Collector, Depends(get_collector)],
    session_scope: Annotated[SessionScope, Depends(get_session_scope)],
    clock: Annotated[Clock, Depends(get_clock)],
    payload: Annotated[RefreshRunCreate | None, Body()] = None,
) -> RefreshRunOut:
    """
    发起更新 / Start a refresh.
    步骤 / Steps
    1. start_refresh：拿到记录与是否新建。/ Get the run and whether it is new.
    2. 新建 → 加入后台任务（响应发出后执行），返回 202；已有 → 状态码改为 200。
       New → queue the background task (runs after the response), 202; existing → 200.
    """
    trigger = payload.trigger if payload is not None else "manual"
    run, created = refresh_service.start_refresh(session, trigger, now)  # 步骤 1 / Step 1
    if created:  # 步骤 2 / Step 2
        background_tasks.add_task(refresh_service.run_refresh, run.id, session_scope, collector, clock)
    else:
        response.status_code = status.HTTP_200_OK
    return RefreshRunOut.model_validate(run)


@router.get("/{run_id}", response_model=RefreshRunOut)
def get_refresh_run(run_id: uuid.UUID, session: DbSession) -> RefreshRunOut:
    """查询更新状态 / Get a run's status."""
    return RefreshRunOut.model_validate(refresh_service.get_refresh_run(session, run_id))
