"""应用级异常与统一异常处理器。

只对新增的科普系统前缀（/api/v1/auth、/api/v1/public、/api/v1/admin、/api/v1/files、
/api/v1/health）启用统一响应封装，既有推演接口的响应结构保持不变。
"""
from typing import Any, Optional

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.responses import error_json

CIVIC_PREFIXES = (
    f"{settings.api_prefix}/auth",
    f"{settings.api_prefix}/public",
    f"{settings.api_prefix}/admin",
    f"{settings.api_prefix}/files",
    f"{settings.api_prefix}/health",
)

STATUS_CODES = {
    400: "BAD_REQUEST",
    401: "AUTH_INVALID_TOKEN",
    403: "AUTH_FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    413: "PAYLOAD_TOO_LARGE",
    415: "UNSUPPORTED_MEDIA_TYPE",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMITED",
    500: "INTERNAL_ERROR",
    503: "SERVICE_UNAVAILABLE",
}


class AppError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: Any = None,
        headers: Optional[dict] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details
        self.headers = headers


class BadRequestError(AppError):
    def __init__(self, message: str = "请求参数不正确", code: str = "BAD_REQUEST", details: Any = None) -> None:
        super().__init__(code, message, 400, details)


class UnauthorizedError(AppError):
    def __init__(self, message: str = "请先登录", code: str = "AUTH_INVALID_TOKEN") -> None:
        super().__init__(code, message, 401)


class ForbiddenError(AppError):
    def __init__(self, message: str = "无权限执行该操作", code: str = "AUTH_FORBIDDEN") -> None:
        super().__init__(code, message, 403)


class NotFoundError(AppError):
    def __init__(self, message: str = "资源不存在", code: str = "NOT_FOUND") -> None:
        super().__init__(code, message, 404)


class ConflictError(AppError):
    def __init__(self, message: str = "资源冲突", code: str = "CONFLICT") -> None:
        super().__init__(code, message, 409)


def is_civic_path(path: str) -> bool:
    return any(path == prefix or path.startswith(prefix + "/") for prefix in CIVIC_PREFIXES)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError):
        return error_json(
            request,
            exc.code,
            exc.message,
            exc.status_code,
            details=exc.details,
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError):
        if not is_civic_path(request.url.path):
            return JSONResponse(status_code=422, content={"detail": jsonable_encoder(exc.errors())})
        details = []
        for item in exc.errors():
            loc = [str(part) for part in item.get("loc", []) if part != "body"]
            details.append(
                {
                    "field": ".".join(loc),
                    "message": item.get("msg", "参数校验失败"),
                    "type": item.get("type", "value_error"),
                }
            )
        return error_json(request, "VALIDATION_ERROR", "请求参数校验失败", 422, details=details)

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        if not is_civic_path(request.url.path):
            return JSONResponse(
                status_code=exc.status_code,
                content={"detail": exc.detail},
                headers=getattr(exc, "headers", None),
            )
        message = exc.detail if isinstance(exc.detail, str) else "请求处理失败"
        code = STATUS_CODES.get(exc.status_code, f"HTTP_{exc.status_code}")
        return error_json(
            request,
            code,
            message,
            exc.status_code,
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        if is_civic_path(request.url.path):
            return error_json(request, "INTERNAL_ERROR", "服务器内部错误", 500)
        return PlainTextResponse("Internal Server Error", status_code=500)
