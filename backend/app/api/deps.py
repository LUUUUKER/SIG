"""
概览 / Overview
---------------
请求级依赖：每个请求一个数据库 Session（结束时关闭，未提交的改动自动回滚）、当前时间。
需要写库的业务函数自己调用 session.commit()，保证响应发出前数据已经落库。
Request-scoped dependencies: one database Session per request (closed afterwards; uncommitted changes
roll back) and the current time. Writing services call session.commit() themselves, so data is stored
before the response is sent.

包含 / Contents
- get_db()：带 yield 的依赖，产出 Session 并在请求结束后关闭。/ yield dependency producing a Session.
- DbSession、Now：在路由参数里直接使用的类型别名。/ annotated aliases for route parameters.
- IncludeDemo：是否包含演示文章（= is_demo_mode()，4b-2）。/ whether demo articles are included (4b-2).
"""

from collections.abc import Iterator
from datetime import datetime
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.clock import get_now
from app.core.config import is_demo_mode
from app.db.session import get_session_factory


def get_db() -> Iterator[Session]:
    """
    数据库 Session / Database session.
    输出 / Output: 产出一个 Session；请求结束（无论成功或出错）都会关闭，未提交的事务随之回滚。
                   Yields a Session that is always closed afterwards; uncommitted work rolls back.
    """
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]
IncludeDemo = Annotated[bool, Depends(is_demo_mode)]
