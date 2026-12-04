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
- ConflictError：与已有数据冲突，如重名、url 重复（409 / conflict）。/ clashes with existing data.
- ForbiddenError：不允许的操作，如删除系统文件夹（403 / forbidden）。/ operation not allowed.
- InvalidInputError：格式正确但业务上不成立的输入（422 / validation_error），如引用了不存在的领域。
  Well-formed input that breaks a business rule, e.g. referencing a missing domain.
- ModelUnavailableError：大模型调用失败（503 / model_unavailable），details 带失败类型（3b）。
  The LLM call failed; details carry the failure kind (3b).
"""

from typing import Any


class AppError(Exception):
    """
    业务错误基类 / Base application error.
    属性 / Attributes: status_code（HTTP 状态码）、code（稳定的错误代码）、message（给人看的说明）、
    details（可选，原样放进错误响应的 details；3b 加入）。/ optional details for the response (3b).
    """

    status_code = 500
    code = "internal_error"

    def __init__(self, message: str, details: list[dict[str, Any]] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details


class NotFoundError(AppError):
    """对象不存在 / Object not found."""

    status_code = 404
    code = "not_found"


class ConflictError(AppError):
    """与已有数据冲突 / Conflicts with existing data."""

    status_code = 409
    code = "conflict"


class ForbiddenError(AppError):
    """不允许的操作 / Operation not allowed."""

    status_code = 403
    code = "forbidden"


class InvalidInputError(AppError):
    """业务上不成立的输入 / Input that breaks a business rule."""

    status_code = 422
    code = "validation_error"


class ModelUnavailableError(AppError):
    """大模型调用失败 / The LLM call failed (timeout, rate limit, bad key, upstream error)."""

    status_code = 503
    code = "model_unavailable"
