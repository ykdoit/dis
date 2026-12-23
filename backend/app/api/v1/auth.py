"""认证接口：注册、登录、刷新、退出、当前用户。"""
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.civic_schemas import LoginIn, RegisterIn, SmsCodeIn, SmsLoginIn, TokenOut, UserOut
from app.core.config import settings
from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.errors import AppError, BadRequestError, ConflictError, ForbiddenError, UnauthorizedError
from app.core.responses import ok
from app.core.security import (
    TokenError,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    token_hash,
    verify_password,
)
from app.core.utils import utcnow
from app.models.civic import Role, User, UserSession
from app.services.audit import client_ip, log_login, log_operation, user_agent
from app.services.sms import create_sms_code, verify_sms_code

router = APIRouter(prefix="/auth", tags=["认证"])


def user_payload(user: User) -> Dict[str, Any]:
    return {
        "id": user.id,
        "username": user.username,
        "phone": user.phone,
        "nickname": user.nickname,
        "avatar_url": user.avatar_url,
        "user_type": user.user_type,
        "status": user.status,
        "roles": sorted([role.code for role in user.roles]),
        "permissions": user.permission_codes(),
        "last_login_at": user.last_login_at,
        "created_at": user.created_at,
    }


def _find_user(db: Session, account: str) -> Optional[User]:
    return (
        db.query(User)
        .options(selectinload(User.roles).selectinload(Role.permissions))
        .filter(or_(User.username == account, User.phone == account))
        .first()
    )


def _find_user_by_phone(db: Session, phone: str) -> Optional[User]:
    return (
        db.query(User)
        .options(selectinload(User.roles).selectinload(Role.permissions))
        .filter(User.phone == phone)
        .first()
    )


def _set_refresh_cookie(response: Response, token: str, max_age: int) -> None:
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=token,
        max_age=max_age,
        path=settings.refresh_cookie_path,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        path=settings.refresh_cookie_path,
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )


def _new_session(db: Session, request: Request, user: User, refresh_token: str, jti: str, expires_at) -> None:
    db.add(
        UserSession(
            user_id=user.id,
            jti=jti,
            token_hash=token_hash(refresh_token),
            expires_at=expires_at,
            ip=client_ip(request),
            user_agent=user_agent(request),
        )
    )


def _login_success_response(
    db: Session,
    request: Request,
    user: User,
    account: str,
    method: str,
):
    access_token, _, _, access_expires_in = create_access_token(user)
    refresh_token, refresh_jti, refresh_expires_at, refresh_max_age = create_refresh_token(user)
    user.last_login_at = utcnow()
    _new_session(db, request, user, refresh_token, refresh_jti, refresh_expires_at)
    log_login(db, request, account, True, user.id)
    log_operation(
        db,
        request,
        user,
        "auth.login",
        "user",
        str(user.id),
        detail={"method": method},
    )
    db.commit()

    data = TokenOut(
        access_token=access_token,
        token_type="bearer",
        expires_in=access_expires_in,
        user=UserOut(**user_payload(user)),
    )
    response = ok(
        request,
        data,
        message="登录成功",
        headers={"Cache-Control": "no-store", "Pragma": "no-cache"},
    )
    _set_refresh_cookie(response, refresh_token, refresh_max_age)
    return response


@router.post("/register", status_code=201)
def register(payload: RegisterIn, request: Request, db: Session = Depends(get_db)):
    if settings.sms_verification_enabled and not (payload.sms_code or "").strip():
        raise BadRequestError("请输入短信验证码", "SMS_CODE_REQUIRED")

    username = payload.username or payload.phone
    existing_phone = db.query(User).filter(User.phone == payload.phone).first()
    if existing_phone is not None:
        raise ConflictError("该手机号已注册")
    existing_username = db.query(User).filter(User.username == username).first()
    if existing_username is not None:
        raise ConflictError("该用户名已被使用")

    role = db.query(Role).filter(Role.code == "public_user").first()
    if role is None:
        raise AppError("INIT_ERROR", "系统基础角色未初始化", 500)

    user = User(
        username=username,
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        nickname=payload.nickname.strip() or f"用户{payload.phone[-4:]}",
        user_type="public",
        status="active",
        roles=[role],
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ConflictError("手机号或用户名已被使用")
    db.refresh(user)
    log_operation(db, request, user, "auth.register", "user", str(user.id))
    db.commit()
    return ok(request, user_payload(user), message="注册成功", status_code=201)


@router.post("/login")
def login(payload: LoginIn, request: Request, db: Session = Depends(get_db)):
    account = payload.account.strip()
    user = _find_user(db, account)
    if user is None or not verify_password(payload.password, user.password_hash):
        log_login(db, request, account, False, user.id if user else None, "账号或密码错误")
        db.commit()
        raise AppError("AUTH_INVALID_CREDENTIALS", "账号或密码错误", 401)

    if user.status != "active":
        log_login(db, request, account, False, user.id, "账号已被禁用")
        db.commit()
        raise ForbiddenError("账号已被禁用，请联系管理员", "ACCOUNT_DISABLED")

    if payload.client == "admin" and user.user_type != "admin":
        log_login(db, request, account, False, user.id, "无后台登录权限")
        db.commit()
        raise ForbiddenError("该账号没有后台登录权限", "AUTH_FORBIDDEN")

    return _login_success_response(db, request, user, account, "password")


@router.post("/sms-codes")
def send_sms_code(payload: SmsCodeIn, request: Request, db: Session = Depends(get_db)):
    if payload.client == "admin":
        user = _find_user_by_phone(db, payload.phone)
        if user is None or user.user_type != "admin" or user.status != "active":
            raise ForbiddenError("该手机号未绑定可用的后台账号", "AUTH_FORBIDDEN")

    data = create_sms_code(db, request, payload.phone, payload.scene, payload.client)
    db.commit()
    return ok(
        request,
        data,
        message="验证码已发送",
        headers={"Cache-Control": "no-store", "Pragma": "no-cache"},
    )


@router.post("/login/sms")
def login_by_sms(payload: SmsLoginIn, request: Request, db: Session = Depends(get_db)):
    account = payload.phone
    try:
        verify_sms_code(db, payload.phone, payload.code, "login", payload.client)
    except AppError as exc:
        log_login(db, request, account, False, failure_reason=exc.message)
        db.commit()
        raise

    user = _find_user_by_phone(db, payload.phone)
    if user is None or user.user_type != "admin":
        log_login(db, request, account, False, user.id if user else None, "无后台登录权限")
        db.commit()
        raise ForbiddenError("该手机号未绑定后台账号", "AUTH_FORBIDDEN")
    if user.status != "active":
        log_login(db, request, account, False, user.id, "账号已被禁用")
        db.commit()
        raise ForbiddenError("账号已被禁用，请联系管理员", "ACCOUNT_DISABLED")

    return _login_success_response(db, request, user, account, "sms")


@router.post("/refresh")
def refresh(request: Request, db: Session = Depends(get_db)):
    token = request.cookies.get(settings.refresh_cookie_name)
    if not token:
        raise UnauthorizedError("刷新凭证缺失，请重新登录")

    try:
        payload = decode_token(token, expected_type="refresh")
    except TokenError as exc:
        raise UnauthorizedError(exc.message, exc.code)

    jti = payload.get("jti") or ""
    session = db.query(UserSession).filter(UserSession.jti == jti).first()
    if session is None or session.token_hash != token_hash(token):
        raise UnauthorizedError("刷新凭证无效，请重新登录", "AUTH_TOKEN_REVOKED")

    if session.revoked_at is not None:
        # 检测到已撤销刷新令牌被重放：撤销该用户全部活跃会话
        db.query(UserSession).filter(
            UserSession.user_id == session.user_id,
            UserSession.revoked_at.is_(None),
        ).update({UserSession.revoked_at: utcnow()}, synchronize_session=False)
        db.commit()
        raise UnauthorizedError("刷新凭证已失效，请重新登录", "AUTH_TOKEN_REVOKED")

    if session.expires_at <= utcnow():
        raise UnauthorizedError("登录状态已过期，请重新登录", "AUTH_TOKEN_EXPIRED")

    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError):
        raise UnauthorizedError("刷新凭证缺少用户信息")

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

    session.revoked_at = utcnow()
    access_token, _, _, access_expires_in = create_access_token(user)
    refresh_token, refresh_jti, refresh_expires_at, refresh_max_age = create_refresh_token(user)
    _new_session(db, request, user, refresh_token, refresh_jti, refresh_expires_at)
    db.commit()

    data = TokenOut(
        access_token=access_token,
        token_type="bearer",
        expires_in=access_expires_in,
        user=UserOut(**user_payload(user)),
    )
    response = ok(
        request,
        data,
        message="刷新成功",
        headers={"Cache-Control": "no-store", "Pragma": "no-cache"},
    )
    _set_refresh_cookie(response, refresh_token, refresh_max_age)
    return response


@router.post("/logout", status_code=204)
def logout(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    token = request.cookies.get(settings.refresh_cookie_name)
    if token:
        try:
            payload = decode_token(token, expected_type="refresh")
            session = db.query(UserSession).filter(UserSession.jti == payload.get("jti", "")).first()
            if session is not None and session.user_id == user.id and session.revoked_at is None:
                session.revoked_at = utcnow()
                db.commit()
        except TokenError:
            pass
    response = Response(status_code=204)
    _clear_refresh_cookie(response)
    return response


@router.get("/me")
def me(request: Request, user: User = Depends(get_current_user)):
    return ok(request, user_payload(user), message="success")
