"""统一成功响应与错误响应封装。"""
from typing import Any, Optional
from uuid import uuid4

from fastapi import Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse


def ensure_request_id(request: Request) -> str:
    rid = getattr(request.state, "request_id", None)
    if not rid:
        rid = request.headers.get("X-Request-ID") or f"req_{uuid4().hex}"
        rid = rid[:64]
        request.state.request_id = rid
    return rid


def ok(
    request: Request,
    data: Any = None,
    message: str = "success",
    status_code: int = 200,
    headers: Optional[dict] = None,
) -> JSONResponse:
    payload = {
        "code": "OK",
        "message": message,
        "data": jsonable_encoder(data),
        "request_id": ensure_request_id(request),
    }
    return JSONResponse(content=payload, status_code=status_code, headers=headers)


def error_json(
    request: Request,
    code: str,
    message: str,
    status_code: int,
    details: Any = None,
    headers: Optional[dict] = None,
) -> JSONResponse:
    payload = {
        "code": code,
        "message": message,
        "data": None,
        "request_id": ensure_request_id(request),
    }
    if details is not None:
        payload["details"] = jsonable_encoder(details)
    return JSONResponse(content=payload, status_code=status_code, headers=headers)


def page_data(items: Any, page: int, page_size: int, total: int) -> dict:
    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": (total + page_size - 1) // page_size if page_size > 0 else 0,
    }
