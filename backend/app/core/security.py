"""密码哈希与 JWT 令牌。

不额外引入 passlib/PyJWT，使用标准库实现 PBKDF2-HMAC-SHA256 与 HS256 JWT，
保持当前 backend/.venv 可直接运行。
"""
import base64
import hashlib
import hmac
import json
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Tuple

from app.core.config import settings
from app.core.utils import utcnow

PBKDF2_ITERATIONS = 390000
PBKDF2_PREFIX = "pbkdf2_sha256"


class TokenError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), PBKDF2_ITERATIONS
    )
    return f"{PBKDF2_PREFIX}${PBKDF2_ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    if not stored:
        return False
    try:
        prefix, iterations_text, salt, expected_hex = stored.split("$", 3)
        if prefix != PBKDF2_PREFIX:
            return False
        iterations = int(iterations_text)
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt), iterations
        )
        return hmac.compare_digest(digest.hex(), expected_hex)
    except (ValueError, TypeError):
        return False


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def _timestamp(dt: datetime) -> int:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp())


def _sign(signing_input: str) -> str:
    signature = hmac.new(
        settings.jwt_secret.encode("utf-8"),
        signing_input.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return _b64encode(signature)


def create_token(
    user: Any, token_type: str, expires_delta: timedelta
) -> Tuple[str, str, datetime, int]:
    now = utcnow()
    expires_at = now + expires_delta
    jti = secrets.token_urlsafe(24)
    roles = sorted([role.code for role in getattr(user, "roles", [])])
    permissions = user.permission_codes() if hasattr(user, "permission_codes") else []
    header = {"alg": settings.jwt_algorithm, "typ": "JWT"}
    payload: Dict[str, Any] = {
        "sub": str(user.id),
        "username": user.username,
        "user_type": user.user_type,
        "roles": roles,
        "permissions": permissions,
        "type": token_type,
        "iat": _timestamp(now),
        "exp": _timestamp(expires_at),
        "jti": jti,
    }
    header_part = _b64encode(json.dumps(header, separators=(",", ":"), sort_keys=True).encode())
    payload_part = _b64encode(
        json.dumps(payload, separators=(",", ":"), ensure_ascii=False, sort_keys=True).encode()
    )
    signing_input = f"{header_part}.{payload_part}"
    token = f"{signing_input}.{_sign(signing_input)}"
    return token, jti, expires_at, int(expires_delta.total_seconds())


def create_access_token(user: Any) -> Tuple[str, str, datetime, int]:
    return create_token(user, "access", timedelta(minutes=settings.access_token_expire_minutes))


def create_refresh_token(user: Any) -> Tuple[str, str, datetime, int]:
    return create_token(user, "refresh", timedelta(days=settings.refresh_token_expire_days))


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def decode_token(token: str, expected_type: Optional[str] = None) -> Dict[str, Any]:
    try:
        header_part, payload_part, signature_part = token.split(".", 2)
    except ValueError:
        raise TokenError("AUTH_INVALID_TOKEN", "登录凭证格式不正确")

    signing_input = f"{header_part}.{payload_part}"
    if not hmac.compare_digest(_sign(signing_input), signature_part):
        raise TokenError("AUTH_INVALID_TOKEN", "登录凭证签名校验失败")

    try:
        header = json.loads(_b64decode(header_part))
        payload = json.loads(_b64decode(payload_part))
    except (ValueError, json.JSONDecodeError):
        raise TokenError("AUTH_INVALID_TOKEN", "登录凭证内容无效")

    if header.get("alg") != settings.jwt_algorithm:
        raise TokenError("AUTH_INVALID_TOKEN", "登录凭证算法不受支持")
    if not isinstance(payload, dict) or not payload.get("sub"):
        raise TokenError("AUTH_INVALID_TOKEN", "登录凭证缺少用户信息")
    exp = payload.get("exp")
    if not isinstance(exp, int) or exp < int(time.time()):
        raise TokenError("AUTH_TOKEN_EXPIRED", "登录状态已失效，请重新登录")
    if expected_type and payload.get("type") != expected_type:
        raise TokenError("AUTH_INVALID_TOKEN", "登录凭证类型不正确")
    return payload
