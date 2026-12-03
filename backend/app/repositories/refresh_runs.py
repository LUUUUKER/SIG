"""
概览 / Overview
---------------
更新记录查询。/ Refresh-run queries.

包含 / Contents
- latest_succeeded_finished_at(session)：最近一次成功更新的完成时间；没有则 None（失败的不算）。
  Finish time of the latest successful run, or None (failed runs are ignored).
"""

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import RefreshRun


def latest_succeeded_finished_at(session: Session) -> datetime | None:
    """最近一次成功更新的完成时间 / Latest successful finish time."""
    statement = select(func.max(RefreshRun.finished_at)).where(RefreshRun.status == "succeeded")
    return session.scalar(statement)
