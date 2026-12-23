"""科普系统后端基础能力测试：初始化种子、统一响应、认证与 RBAC。

用法：在 backend 目录下  .venv/bin/python tests/test_auth_rbac.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _test_env import make_test_password, prepare_test_env

prepare_test_env()

from fastapi import Depends
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.db import SessionLocal
from app.core.deps import require_permission
from app.main import app
from app.models.civic import (
    Activity,
    Category,
    Content,
    Disaster,
    Exam,
    LoginLog,
    OperationLog,
    Place,
    Question,
    QuizActivity,
)

# 仅测试进程挂载的 RBAC 探针路由，不进入生产源码
@app.get("/api/v1/admin/test-rbac")
def _rbac_probe(user=Depends(require_permission("system:config:manage"))):
    return {"ok": True, "username": user.username}


def _assert_envelope(body: dict, code: str = "OK") -> None:
    assert body["code"] == code, body
    assert "message" in body and "data" in body and "request_id" in body, body


def main() -> None:
    suffix = str(int(time.time() * 1000))[-8:]
    phone = f"139{suffix}"
    username = f"pub_{suffix}"
    password = make_test_password("Pub")
    wrong_password = make_test_password("Wrong")

    with TestClient(app) as client:
        # 1. 健康检查与统一响应
        health = client.get("/api/v1/health")
        assert health.status_code == 200, health.text
        body = health.json()
        _assert_envelope(body)
        assert body["data"]["status"] == "ok" and body["data"]["database"] == "ok", body
        assert health.headers.get("X-Request-ID") == body["request_id"]
        print("health envelope: ok")

        # 2. 旧接口与旧 404 结构保持兼容
        legacy_models = client.get("/api/v1/models")
        assert legacy_models.status_code == 200 and isinstance(legacy_models.json(), list)
        legacy_404 = client.get("/api/v1/models/not-exist")
        assert legacy_404.status_code == 404
        assert legacy_404.json() == {"detail": "模型不存在"}, legacy_404.text
        print("legacy compatibility: ok")

        # 3. 统一错误与请求号透传
        unauth = client.get("/api/v1/auth/me", headers={"X-Request-ID": "trace-auth-test-1"})
        assert unauth.status_code == 401, unauth.text
        body = unauth.json()
        _assert_envelope(body, "AUTH_INVALID_TOKEN")
        assert body["request_id"] == "trace-auth-test-1" and body["data"] is None
        assert unauth.headers.get("X-Request-ID") == "trace-auth-test-1"
        invalid = client.post("/api/v1/auth/login", json={"account": "nobody"})
        assert invalid.status_code == 422, invalid.text
        _assert_envelope(invalid.json(), "VALIDATION_ERROR")
        assert invalid.json()["details"], invalid.json()
        print("error envelope: ok")

        # 4. 管理员登录、me 与 RBAC
        wrong = client.post(
            "/api/v1/auth/login",
            json={"account": settings.seed_admin_username, "password": wrong_password, "client": "admin"},
        )
        assert wrong.status_code == 401, wrong.text
        _assert_envelope(wrong.json(), "AUTH_INVALID_CREDENTIALS")

        admin_login = client.post(
            "/api/v1/auth/login",
            json={
                "account": settings.seed_admin_username,
                "password": settings.seed_admin_password,
                "client": "admin",
            },
        )
        assert admin_login.status_code == 200, admin_login.text
        admin_body = admin_login.json()
        _assert_envelope(admin_body)
        admin_token = admin_body["data"]["access_token"]
        assert "system_admin" in admin_body["data"]["user"]["roles"]
        assert "system:config:manage" in admin_body["data"]["user"]["permissions"]
        assert settings.refresh_cookie_name in admin_login.cookies
        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        admin_me = client.get("/api/v1/auth/me", headers=admin_headers)
        assert admin_me.status_code == 200, admin_me.text
        assert admin_me.json()["data"]["username"] == settings.seed_admin_username
        probe_admin = client.get("/api/v1/admin/test-rbac", headers=admin_headers)
        assert probe_admin.status_code == 200 and probe_admin.json()["ok"] is True, probe_admin.text
        print("admin login & rbac allow: ok")

        # 4.1 后台手机号验证码登录（本地模拟短信）
        roles_resp = client.get("/api/v1/admin/roles", headers=admin_headers)
        assert roles_resp.status_code == 200, roles_resp.text
        system_role = next(
            item for item in roles_resp.json()["data"]["items"] if item["code"] == "system_admin"
        )
        sms_phone = f"137{suffix}"
        sms_username = f"sms_admin_{suffix}"
        created_admin = client.post(
            "/api/v1/admin/users",
            headers=admin_headers,
            json={
                "username": sms_username,
                "password": password,
                "nickname": "短信登录管理员",
                "phone": sms_phone,
                "user_type": "admin",
                "status": "active",
                "role_ids": [system_role["id"]],
            },
        )
        assert created_admin.status_code == 201, created_admin.text

        send_code = client.post(
            "/api/v1/auth/sms-codes",
            json={"phone": sms_phone, "scene": "login", "client": "admin"},
        )
        assert send_code.status_code == 200, send_code.text
        _assert_envelope(send_code.json())
        send_data = send_code.json()["data"]
        assert send_data["expires_in"] > 0 and send_data["resend_after"] > 0, send_data
        debug_code = send_data.get("debug_code")
        assert debug_code and len(debug_code) == 6 and debug_code.isdigit(), send_data

        cooldown = client.post(
            "/api/v1/auth/sms-codes",
            json={"phone": sms_phone, "scene": "login", "client": "admin"},
        )
        assert cooldown.status_code == 429, cooldown.text
        _assert_envelope(cooldown.json(), "SMS_RATE_LIMITED")

        wrong_code = f"{(int(debug_code) + 1) % 1000000:06d}"
        wrong_sms_login = client.post(
            "/api/v1/auth/login/sms",
            json={"phone": sms_phone, "code": wrong_code, "client": "admin"},
        )
        assert wrong_sms_login.status_code == 401, wrong_sms_login.text
        _assert_envelope(wrong_sms_login.json(), "SMS_CODE_INVALID")

        sms_login = client.post(
            "/api/v1/auth/login/sms",
            json={"phone": sms_phone, "code": debug_code, "client": "admin"},
        )
        assert sms_login.status_code == 200, sms_login.text
        sms_body = sms_login.json()
        _assert_envelope(sms_body)
        assert sms_body["data"]["user"]["username"] == sms_username, sms_body
        assert "system_admin" in sms_body["data"]["user"]["roles"], sms_body
        assert settings.refresh_cookie_name in sms_login.cookies

        reused = client.post(
            "/api/v1/auth/login/sms",
            json={"phone": sms_phone, "code": debug_code, "client": "admin"},
        )
        assert reused.status_code == 401, reused.text
        _assert_envelope(reused.json(), "SMS_CODE_INVALID")
        print("admin sms login: ok")

        # 5. 注册、公众登录与越权拒绝
        reg = client.post(
            "/api/v1/auth/register",
            json={"username": username, "phone": phone, "password": password, "nickname": "测试公众"},
        )
        assert reg.status_code == 201, reg.text
        _assert_envelope(reg.json())
        assert "public_user" in reg.json()["data"]["roles"]
        dup = client.post(
            "/api/v1/auth/register",
            json={"username": username + "_x", "phone": phone, "password": password},
        )
        assert dup.status_code == 409 and dup.json()["code"] == "CONFLICT", dup.text

        public_admin_login = client.post(
            "/api/v1/auth/login",
            json={"account": phone, "password": password, "client": "admin"},
        )
        assert public_admin_login.status_code == 403, public_admin_login.text
        _assert_envelope(public_admin_login.json(), "AUTH_FORBIDDEN")

        public_sms_code = client.post(
            "/api/v1/auth/sms-codes",
            json={"phone": phone, "scene": "login", "client": "admin"},
        )
        assert public_sms_code.status_code == 403, public_sms_code.text
        _assert_envelope(public_sms_code.json(), "AUTH_FORBIDDEN")

        public_login = client.post(
            "/api/v1/auth/login",
            json={"account": phone, "password": password, "client": "public"},
        )
        assert public_login.status_code == 200, public_login.text
        public_token = public_login.json()["data"]["access_token"]
        public_headers = {"Authorization": f"Bearer {public_token}"}
        probe_public = client.get("/api/v1/admin/test-rbac", headers=public_headers)
        assert probe_public.status_code == 403, probe_public.text
        _assert_envelope(probe_public.json(), "AUTH_FORBIDDEN")
        print("register/login & rbac deny: ok")

        # 6. 刷新令牌旋转与旧令牌重放撤销
        old_refresh = client.cookies.get(settings.refresh_cookie_name)
        assert old_refresh, "登录后未写入刷新 Cookie"
        refreshed = client.post("/api/v1/auth/refresh")
        assert refreshed.status_code == 200, refreshed.text
        new_token = refreshed.json()["data"]["access_token"]
        new_refresh = client.cookies.get(settings.refresh_cookie_name)
        assert new_token != public_token and new_refresh and new_refresh != old_refresh
        me_new = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {new_token}"})
        assert me_new.status_code == 200, me_new.text

        client.cookies.clear()
        replay = client.post(
            "/api/v1/auth/refresh",
            headers={"Cookie": f"{settings.refresh_cookie_name}={old_refresh}"},
        )
        assert replay.status_code == 401, replay.text
        assert replay.json()["code"] == "AUTH_TOKEN_REVOKED", replay.text
        stale_new = client.post(
            "/api/v1/auth/refresh",
            headers={"Cookie": f"{settings.refresh_cookie_name}={new_refresh}"},
        )
        assert stale_new.status_code == 401, stale_new.text
        print("refresh rotation & reuse detection: ok")

        # 7. 退出登录清理 Cookie
        logout = client.post("/api/v1/auth/logout", headers=public_headers)
        assert logout.status_code == 204, logout.text
        no_refresh = client.post("/api/v1/auth/refresh")
        assert no_refresh.status_code == 401, no_refresh.text
        print("logout: ok")

    # 8. 种子数据与审计日志
    db = SessionLocal()
    try:
        assert db.query(Disaster).count() >= 6
        assert db.query(Category).count() >= 6
        assert db.query(Content).filter(Content.status == "published").count() >= 3
        assert db.query(Place).filter(Place.status == "published").count() >= 2
        assert db.query(Question).count() >= 3
        assert db.query(Exam).count() >= 1
        assert db.query(QuizActivity).count() >= 1
        assert db.query(Activity).count() >= 1
        assert db.query(LoginLog).filter(LoginLog.success.is_(True)).count() >= 1
        assert db.query(LoginLog).filter(LoginLog.success.is_(False)).count() >= 1
        assert db.query(OperationLog).count() >= 1
    finally:
        db.close()
    print("seed & audit logs: ok")
    print("AUTH_RBAC_OK")


if __name__ == "__main__":
    main()
