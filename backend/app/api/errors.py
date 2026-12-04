"""
概览 / Overview
---------------
异常处理器：把各种错误统一翻译成 {"error": {...}} 格式。
Exception handlers that turn every kind of error into the unified {"error": {...}} body.

包含 / Contents
- error_response(status_code, code, message, details)：构造统一格式的 JSONResponse。
- register_error_handlers(app)：注册四类处理器：
  1. AppError（业务错误，如 NotFoundError → 404 not_found）。/ domain errors.
  2. RequestValidationError（参数不合法 → 422 validation_error，附逐项原因）。/ invalid input.
  3. StarletteHTTPException（如未知路由 → 404 not_found）。/ framework HTTP errors.
  4. Exception（未预料的错误 → 500 internal_error，不泄露内部细节）。/ anything else.
"""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.errors import AppError
from app.schemas.errors import ErrorDetail, ErrorResponse

HTTP_STATUS_CODES = {404: "not_found", 405: "method_not_allowed"}


def error_response(
    status_code: int, code: str, message: str, details: list[dict[str, Any]] | None = None
) -> JSONResponse:
    """
    统一错误响应 / Unified error response.
    输出 / Output: JSONResponse，正文为 ErrorResponse；details 为空时不输出该字段。
                   A JSONResponse with an ErrorResponse body; details omitted when empty.
    """
    body = ErrorResponse(error=ErrorDetail(code=code, message=message, details=details))
    return JSONResponse(status_code=status_code, content=body.model_dump(exclude_none=True))


def register_error_handlers(app: FastAPI) -> None:
    """注册异常处理器 / Register exception handlers (see the module overview)."""

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, error: AppError) -> JSONResponse:
        return error_response(error.status_code, error.code, error.message, error.details)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, error: RequestValidationError) -> JSONResponse:
        details = [{"loc": list(item["loc"]), "message": item["msg"]} for item in error.errors()]
        return error_response(422, "validation_error", "请求参数不合法", details)

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(_request: Request, error: StarletteHTTPException) -> JSONResponse:
        code = HTTP_STATUS_CODES.get(error.status_code, "http_error")
        message = "资源不存在" if error.status_code == 404 else str(error.detail)
        return error_response(error.status_code, code, message)

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, _error: Exception) -> JSONResponse:
        return error_response(500, "internal_error", "服务器内部错误")
