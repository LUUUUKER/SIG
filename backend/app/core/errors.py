"""
概览 / Overview
---------------
业务错误类型：services 抛出它们，api/errors.py 把它们统一翻译成 HTTP 响应。放在 core 里，
是为了让 services 不需要反向依赖 api 层。
Domain error types. Services raise them and api/errors.py turns them into HTTP responses. They live in
core so services never depend on the api layer.

包含 / Contents
- AppError：所有业务错误的基类，带 HTTP 状态码与错误代码。/ base class with status and code.
- NotFoundError：请求的对象不存在（404 / not_found）。/ requested object does not exist.
"""


class AppError(Exception):
    """
    业务错误基类 / Base application error.
    属性 / Attributes: status_code（HTTP 状态码）、code（稳定的错误代码）、message（给人看的说明）。
    """

    status_code = 500
    code = "internal_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(AppError):
    """对象不存在 / Object not found."""

    status_code = 404
    code = "not_found"
