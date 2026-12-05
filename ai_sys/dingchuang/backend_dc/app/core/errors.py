"""统一错误处理：请求跟踪号、结构化错误响应、完整堆栈日志。

前端从响应头 X-Request-ID 拿到跟踪号，出问题时把跟踪号发过来，
后端日志里按 rid 一搜就能定位到完整堆栈。
"""

from __future__ import annotations

import logging
import time
import traceback
import uuid
from datetime import datetime
from typing import Any, Awaitable, Callable

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings

REQUEST_ID_HEADER = "X-Request-ID"

logger = logging.getLogger("app.error")
access_logger = logging.getLogger("app.access")


def new_request_id() -> str:
    return uuid.uuid4().hex[:12]


def get_request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _format_trace(exc: BaseException, limit: int | None = None) -> str:
    text = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    if limit is None:
        return text
    return "\n".join(text.strip().splitlines()[-limit:])


def error_response(
    request: Request,
    status_code: int,
    message: str,
    *,
    detail: Any = None,
    code: int | str | None = None,
    extra: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """统一的错误响应体，字段固定，前端可稳定解析。"""
    rid = get_request_id(request)
    body: dict[str, Any] = {
        "code": code if code is not None else status_code,
        "message": message,
        "detail": message if detail is None else detail,
        "request_id": rid,
        "path": request.url.path,
        "method": request.method,
        "time": _now(),
    }
    if extra:
        body.update({key: value for key, value in extra.items() if value is not None})

    response_headers = {REQUEST_ID_HEADER: rid}
    if headers:
        response_headers.update(headers)
    return JSONResponse(status_code=status_code, content=body, headers=response_headers)


class RequestContextMiddleware(BaseHTTPMiddleware):
    """给每个请求分配跟踪号，并记录一行访问日志（含耗时）。"""

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        rid = request.headers.get(REQUEST_ID_HEADER) or new_request_id()
        request.state.request_id = rid
        target = request.url.path
        if request.url.query:
            target = f"{target}?{request.url.query}"

        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            elapsed = (time.perf_counter() - started) * 1000
            logger.exception(
                "请求中断 | rid=%s | %s %s | %.1fms",
                rid,
                request.method,
                target,
                elapsed,
            )
            raise

        elapsed = (time.perf_counter() - started) * 1000
        response.headers[REQUEST_ID_HEADER] = rid
        level = logging.WARNING if response.status_code >= 400 else logging.INFO
        access_logger.log(
            level,
            "%s %s -> %s | %.1fms | rid=%s",
            request.method,
            target,
            response.status_code,
            elapsed,
            rid,
        )
        return response


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        rid = get_request_id(request)
        detail = exc.detail
        if isinstance(detail, str):
            message = detail
        elif isinstance(detail, dict) and "message" in detail:
            message = str(detail["message"])
        else:
            message = "请求失败"

        log = logger.warning if exc.status_code < 500 else logger.error
        log(
            "业务异常 | rid=%s | %s %s | %s | %s",
            rid,
            request.method,
            request.url.path,
            exc.status_code,
            detail,
        )
        return error_response(
            request,
            exc.status_code,
            message,
            detail=detail,
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        rid = get_request_id(request)
        errors: list[dict[str, Any]] = []
        for item in exc.errors():
            loc = [str(part) for part in item.get("loc", ()) if part != "body"]
            errors.append(
                {
                    "field": ".".join(loc) or "(请求体)",
                    "message": item.get("msg", "参数不合法"),
                    "type": item.get("type", ""),
                }
            )
        logger.warning(
            "参数校验失败 | rid=%s | %s %s | %s",
            rid,
            request.method,
            request.url.path,
            errors,
        )
        return error_response(
            request,
            422,
            "请求参数校验失败：" + "；".join(f"{e['field']} {e['message']}" for e in errors),
            detail=errors,
        )

    @app.exception_handler(SQLAlchemyError)
    async def handle_db_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        rid = get_request_id(request)
        logger.error(
            "数据库异常 | rid=%s | %s %s\n%s",
            rid,
            request.method,
            request.url.path,
            _format_trace(exc),
        )
        detail = (
            f"{type(exc).__name__}: {exc}"
            if settings.DEBUG
            else "数据库操作失败，请稍后重试或联系管理员"
        )
        return error_response(
            request,
            500,
            f"数据库异常（跟踪号 {rid}）",
            detail=detail,
            code="DB_ERROR",
        )

    @app.exception_handler(Exception)
    async def handle_unhandled(request: Request, exc: Exception) -> JSONResponse:
        rid = get_request_id(request)
        logger.error(
            "未捕获异常 | rid=%s | %s %s\n%s",
            rid,
            request.method,
            request.url.path,
            _format_trace(exc),
        )
        return error_response(
            request,
            500,
            f"服务器内部错误（跟踪号 {rid}）",
            detail=(
                f"{type(exc).__name__}: {exc}"
                if settings.DEBUG
                else "服务器内部错误，请把跟踪号发给管理员"
            ),
            extra={"trace": _format_trace(exc, limit=15) if settings.DEBUG else None},
        )
