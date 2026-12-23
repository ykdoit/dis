"""短信验证码：本地模拟发送、频控与校验。

当前项目不接第三方短信服务，验证码由本地生成并在开发模式返回 debug_code；
后续接入真实服务商时，只需替换这里的发送实现，接口与校验逻辑保持不变。
"""
import hashlib
import hmac
import secrets
from datetime import timedelta
from typing import Any, Dict

from fastapi import Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError, UnauthorizedError
from app.core.utils import utcnow
from app.models.civic import SmsVerificationCode
from app.services.audit import client_ip


def _code_digest(phone: str, scene: str, client: str, code: str) -> str:
    payload = f"{phone}:{scene}:{client}:{code}".encode("utf-8")
    return hmac.new(settings.jwt_secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def create_sms_code(
    db: Session,
    request: Request,
    phone: str,
    scene: str,
    client: str,
) -> Dict[str, Any]:
    now = utcnow()
    latest = (
        db.query(SmsVerificationCode)
        .filter(
            SmsVerificationCode.phone == phone,
            SmsVerificationCode.scene == scene,
            SmsVerificationCode.client == client,
        )
        .order_by(SmsVerificationCode.created_at.desc(), SmsVerificationCode.id.desc())
        .first()
    )
    if latest is not None:
        elapsed = (now - latest.created_at).total_seconds()
        wait = int(settings.sms_code_resend_seconds - elapsed)
        if wait > 0:
            raise AppError(
                "SMS_RATE_LIMITED",
                f"验证码发送过于频繁，请 {wait} 秒后重试",
                429,
                details={"retry_after": wait},
                headers={"Retry-After": str(wait)},
            )

    db.query(SmsVerificationCode).filter(
        SmsVerificationCode.phone == phone,
        SmsVerificationCode.scene == scene,
        SmsVerificationCode.client == client,
        SmsVerificationCode.used_at.is_(None),
    ).update({SmsVerificationCode.used_at: now}, synchronize_session=False)

    code = f"{secrets.randbelow(1000000):06d}"
    db.add(
        SmsVerificationCode(
            phone=phone,
            scene=scene,
            client=client,
            code_hash=_code_digest(phone, scene, client, code),
            expires_at=now + timedelta(seconds=settings.sms_code_ttl_seconds),
            ip=client_ip(request),
        )
    )
    db.flush()

    data: Dict[str, Any] = {
        "expires_in": settings.sms_code_ttl_seconds,
        "resend_after": settings.sms_code_resend_seconds,
    }
    if settings.sms_mock_enabled:
        data["debug_code"] = code
    return data


def verify_sms_code(
    db: Session,
    phone: str,
    code: str,
    scene: str,
    client: str,
) -> SmsVerificationCode:
    now = utcnow()
    row = (
        db.query(SmsVerificationCode)
        .filter(
            SmsVerificationCode.phone == phone,
            SmsVerificationCode.scene == scene,
            SmsVerificationCode.client == client,
            SmsVerificationCode.used_at.is_(None),
        )
        .order_by(SmsVerificationCode.created_at.desc(), SmsVerificationCode.id.desc())
        .first()
    )
    if row is None:
        raise UnauthorizedError("验证码无效，请重新获取", "SMS_CODE_INVALID")
    if row.expires_at <= now:
        row.used_at = now
        db.flush()
        raise UnauthorizedError("验证码已过期，请重新获取", "SMS_CODE_EXPIRED")
    if row.attempts >= settings.sms_code_max_attempts:
        row.used_at = now
        db.flush()
        raise UnauthorizedError("验证码错误次数过多，请重新获取", "SMS_CODE_INVALID")
    if not hmac.compare_digest(row.code_hash, _code_digest(phone, scene, client, code)):
        row.attempts += 1
        if row.attempts >= settings.sms_code_max_attempts:
            row.used_at = now
        db.flush()
        raise UnauthorizedError("验证码错误", "SMS_CODE_INVALID")

    row.used_at = now
    db.flush()
    return row
