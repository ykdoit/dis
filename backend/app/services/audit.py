"""登录日志与操作日志写入辅助。调用方负责 commit。"""
from typing import Any, Optional

from fastapi import Request
from sqlalchemy.orm import Session

from app.core.responses import ensure_request_id
from app.models.civic import LoginLog, OperationLog, User


def client_ip(request: Optional[Request]) -> str:
    if request is None:
        return ""
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return (request.client.host if request.client else "")[:64]


def user_agent(request: Optional[Request]) -> str:
    if request is None:
        return ""
    return (request.headers.get("User-Agent") or "")[:255]


def log_login(
    db: Session,
    request: Optional[Request],
    account: str,
    success: bool,
    user_id: Optional[int] = None,
    failure_reason: Optional[str] = None,
) -> None:
    db.add(
        LoginLog(
            user_id=user_id,
            account=(account or "")[:64],
            success=success,
            failure_reason=(failure_reason or "")[:255] if failure_reason else None,
            ip=client_ip(request),
            user_agent=user_agent(request),
        )
    )


def log_operation(
    db: Session,
    request: Optional[Request],
    user: Optional[User],
    action: str,
    resource_type: str = "",
    resource_id: Optional[str] = None,
    result: str = "success",
    detail: Optional[dict[str, Any]] = None,
) -> None:
    db.add(
        OperationLog(
            operator_id=user.id if user else None,
            operator_name=user.username if user else "",
            action=action[:64],
            resource_type=resource_type[:64],
            resource_id=str(resource_id) if resource_id is not None else None,
            method=request.method if request else "",
            path=request.url.path[:255] if request else "",
            request_id=ensure_request_id(request) if request else "",
            ip=client_ip(request),
            result=result[:16],
            detail=detail or {},
        )
    )
