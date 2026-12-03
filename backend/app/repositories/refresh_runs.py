"""
概览 / Overview
---------------
更新记录查询。/ Refresh-run queries.

包含 / Contents
- latest_succeeded_finished_at(session)：最近一次成功更新的完成时间；没有则 None（失败的不算）。
  Finish time of the latest successful run, or None (failed runs are ignored).
- get(session, run_id)：按 ID 取更新记录。/ one run or None.
- get_running(session)：进行中的那条（最多一条），没有则 None。/ the running run, if any.
"""

import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import RefreshRun


def latest_succeeded_finished_at(session: Session) -> datetime | None:
    """最近一次成功更新的完成时间 / Latest successful finish time."""
    statement = select(func.max(RefreshRun.finished_at)).where(RefreshRun.status == "succeeded")
    return session.scalar(statement)


def get(session: Session, run_id: uuid.UUID) -> RefreshRun | None:
    """按 ID 取更新记录 / Get a run by id."""
    return session.get(RefreshRun, run_id)


def get_running(session: Session) -> RefreshRun | None:
    """进行中的更新 / The running run (at most one exists)."""
    return session.scalars(select(RefreshRun).where(RefreshRun.status == "running")).one_or_none()
