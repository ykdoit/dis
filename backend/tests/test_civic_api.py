"""科普系统 REST API 契约与异常/权限边界验证。

在 backend 目录执行：.venv/bin/python tests/test_civic_api.py
"""
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _test_env import make_test_password, prepare_test_env

prepare_test_env()

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app


def main() -> None:
    suffix = uuid.uuid4().hex[:8]
    password = make_test_password("Api")
    wrong_password = make_test_password("Wrong")
    smtp_value = make_test_password("Smtp")
    with TestClient(app) as client:
        # 未登录访问管理端
        assert client.get("/api/v1/admin/contents").status_code == 401
        assert client.get("/api/v1/admin/users").status_code == 401

        # 公开错误结构包含 code/message/request_id
        missing = client.get("/api/v1/public/contents/99999999")
        assert missing.status_code == 404
        body = missing.json()
        assert body["code"] != "OK" and body["message"] and body["request_id"]

        # 管理员登录、错误密码、不存在的账号
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"account": settings.seed_admin_username, "password": wrong_password, "client": "admin"},
            ).status_code
            == 401
        )
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"account": f"nobody_{suffix}", "password": wrong_password, "client": "public"},
            ).status_code
            == 401
        )
        token = client.post(
            "/api/v1/auth/login",
            json={
                "account": settings.seed_admin_username,
                "password": settings.seed_admin_password,
                "client": "admin",
            },
        ).json()["data"]["access_token"]
        admin = {"Authorization": f"Bearer {token}"}

        # 注册校验、重复注册、公众 token 越权
        phone = "139" + str(uuid.uuid4().int)[-8:]
        username = f"api_{suffix}"
        bad = client.post(
            "/api/v1/auth/register",
            json={"username": username, "password": "123", "phone": phone},
        )
        assert bad.status_code in (400, 422)
        ok_reg = client.post(
            "/api/v1/auth/register",
            json={"username": username, "password": password, "phone": phone},
        )
        assert ok_reg.status_code == 201
        dup = client.post(
            "/api/v1/auth/register",
            json={"username": username, "password": password, "phone": phone},
        )
        assert dup.status_code == 409
        user_token = client.post(
            "/api/v1/auth/login",
            json={"account": username, "password": password},
        ).json()["data"]["access_token"]
        user = {"Authorization": f"Bearer {user_token}"}
        assert client.get("/api/v1/admin/contents", headers=user).status_code == 403
        assert client.get("/api/v1/admin/statistics/overview", headers=user).status_code == 403
        assert client.get("/api/v1/admin/users", headers=user).status_code == 403

        # 分页契约
        page = client.get("/api/v1/public/contents", params={"page": 1, "page_size": 2}).json()["data"]
        assert page["page"] == 1 and page["page_size"] == 2 and len(page["items"]) <= 2

        # 管理端字典与系统配置：敏感配置脱敏
        cfg = client.put(
            "/api/v1/admin/configs",
            headers=admin,
            json={"smtp_password": smtp_value, "site_name": f"站点-{suffix}"},
        ).json()["data"]["items"]
        smtp = next(item for item in cfg if item["key"] == "smtp_password")
        assert smtp["sensitive"] is True and smtp["value"] == "******"
        assert client.get("/api/v1/admin/configs", headers=admin).status_code == 200

        dtype = client.post(
            "/api/v1/admin/dicts",
            headers=admin,
            json={"code": f"dt_{suffix}", "name": "测试字典", "description": "测试"},
        )
        assert dtype.status_code == 201
        type_id = dtype.json()["data"]["id"]
        items_resp = client.put(
            f"/api/v1/admin/dicts/{type_id}/items",
            headers=admin,
            json={"items": [{"label": "选项一", "value": "1", "sort_order": 1}]},
        )
        assert items_resp.status_code == 200
        assert len(client.get(f"/api/v1/admin/dicts/{type_id}/items", headers=admin).json()["data"]["items"]) == 1
        assert client.get("/api/v1/admin/logs/operation", headers=admin).status_code == 200

        # 状态机/非法参数
        content = client.post(
            "/api/v1/admin/contents",
            headers=admin,
            json={
                "title": f"非法状态内容-{suffix}",
                "summary": "x",
                "body": "x",
                "disaster_id": 1,
                "category_id": 1,
                "content_type": "article",
            },
        )
        assert content.status_code == 201
        cid = content.json()["data"]["id"]
        invalid = client.patch(
            f"/api/v1/admin/contents/{cid}/status",
            headers=admin,
            json={"status": "not-a-status"},
        )
        assert invalid.status_code in (400, 422)
        # 非法状态不会破坏草稿内容，仍可正常提交审核
        assert client.post(
            f"/api/v1/admin/contents/{cid}/submit-review",
            headers=admin,
            json={"comment": "提交"},
        ).status_code == 200

        # 文件类型白名单与权限
        assert client.post(
            "/api/v1/files",
            headers=admin,
            files={"file": ("x.exe", b"MZ", "application/octet-stream")},
        ).status_code in (400, 415, 422)
        assert client.delete(f"/api/v1/files/{uuid.uuid4().hex}", headers=admin).status_code == 404

        # 登出清理会话（access token 为无状态短令牌，由过期时间控制）
        logout = client.post("/api/v1/auth/logout", headers=user)
        assert logout.status_code == 204
        refreshed = client.post("/api/v1/auth/refresh")
        assert refreshed.status_code in (200, 401)

        print("CIVIC_API_OK")


if __name__ == "__main__":
    main()
