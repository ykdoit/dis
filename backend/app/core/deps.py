"""鉴权与 RBAC 依赖。"""
from typing import Optional

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session, selectinload

from app.core.db import get_db
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.security import TokenError, decode_token
from app.models.civic import Role, User

bearer_scheme = HTTPBearer(auto_error=False)


def _load_user(db: Session, token: str) -> User:
    try:
        payload = decode_token(token, expected_type="access")
    except TokenError as exc:
        raise UnauthorizedError(exc.message, exc.code)
    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError):
        raise UnauthorizedError("登录凭证缺少用户信息")
    user = (
        db.query(User)
        .options(selectinload(User.roles).selectinload(Role.permissions))
        .filter(User.id == user_id)
        .first()
    )
    if user is None:
        raise UnauthorizedError("登录用户不存在或已被删除")
    if user.status != "active":
        raise ForbiddenError("账号已被禁用", "ACCOUNT_DISABLED")
    return user


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("请先登录")
    user = _load_user(db, credentials.credentials)
    request.state.user = user
    return user


def get_optional_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Optional[User]:
    if credentials is None or not credentials.credentials:
        return None
    user = _load_user(db, credentials.credentials)
    request.state.user = user
    return user


def get_current_admin(user: User = Depends(get_current_user)) -> User:
    if user.user_type != "admin":
        raise ForbiddenError("需要管理员权限")
    return user


def require_permission(permission: str):
    """返回校验指定权限码的依赖。"""

    def dependency(user: User = Depends(get_current_admin)) -> User:
        if not user.has_permission(permission):
            raise ForbiddenError(f"缺少权限：{permission}")
        return user

    return dependency


def require_any_permission(*permissions: str):
    """任一权限码满足即可。"""

    def dependency(user: User = Depends(get_current_admin)) -> User:
        if not any(user.has_permission(code) for code in permissions):
            raise ForbiddenError(f"缺少权限：{' 或 '.join(permissions)}")
        return user

    return dependency
