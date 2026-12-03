"""
概览 / Overview
---------------
统一错误响应格式：{"error": {"code": ..., "message": ..., "details": [...]}}。前端据 code 区分错误类型
（例如 not_found → NotFoundError），不依赖中文说明文字。
Unified error body. The frontend branches on the stable code (e.g. not_found → NotFoundError), never on
the human-readable message.

包含 / Contents
- ErrorDetail、ErrorResponse。
"""

from typing import Any

from pydantic import BaseModel


class ErrorDetail(BaseModel):
    """错误内容 / Error content."""

    code: str
    message: str
    details: list[dict[str, Any]] | None = None


class ErrorResponse(BaseModel):
    """错误响应 / Error response."""

    error: ErrorDetail
