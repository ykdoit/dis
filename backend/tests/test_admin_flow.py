"""管理后台端到端流程测试：.venv/bin/python tests/test_admin_flow.py"""
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _test_env import prepare_test_env

prepare_test_env()

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app


def main() -> None:
    suffix = uuid.uuid4().hex[:8]
    with TestClient(app) as client:
        login = client.post("/api/v1/auth/login", json={
            "account": settings.seed_admin_username,
            "password": settings.seed_admin_password,
            "client": "admin",
        })
        assert login.status_code == 200, login.text
        headers = {"Authorization": f"Bearer {login.json()['data']['access_token']}"}

        # 内容：创建 -> 送审 -> 审核通过 -> 下架 -> 删除
        content = client.post("/api/v1/admin/contents", headers=headers, json={
            "title": f"流程测试内容-{suffix}", "summary": "端到端流程", "body": "正文",
            "content_type": "article",
        })
        assert content.status_code in (200, 201), content.text
        content_id = content.json()["data"]["id"]
        submitted = client.post(f"/api/v1/admin/contents/{content_id}/submit-review", headers=headers)
        assert submitted.status_code == 200, submitted.text
        reviewed = client.patch(f"/api/v1/admin/contents/{content_id}/review", headers=headers,
                                json={"decision": "approve", "comment": "自动化通过"})
        assert reviewed.status_code == 200, reviewed.text
        offline = client.patch(f"/api/v1/admin/contents/{content_id}/status", headers=headers,
                               json={"status": "offline"})
        assert offline.status_code == 200, offline.text
        deleted = client.delete(f"/api/v1/admin/contents/{content_id}", headers=headers)
        assert deleted.status_code in (200, 204), deleted.text

        # 场所：创建 -> 更新 -> 操作状态 -> 导出 -> 删除
        place = client.post("/api/v1/admin/places", headers=headers, json={
            "name": f"流程测试场所-{suffix}", "address": "测试地址", "longitude": 116.4,
            "latitude": 39.9, "capacity": 100, "level": "A", "description": "流程测试",
            "facilities": ["water"], "images": [],
        })
        assert place.status_code in (200, 201), place.text
        place_id = place.json()["data"]["id"]
        updated = client.put(f"/api/v1/admin/places/{place_id}", headers=headers,
                             json={"capacity": 200, "address": "更新地址"})
        assert updated.status_code == 200, updated.text
        status_res = client.patch(f"/api/v1/admin/places/{place_id}/operation-status", headers=headers,
                                  json={"status": "open"})
        assert status_res.status_code == 200, status_res.text
        exported = client.get("/api/v1/admin/places/export", headers=headers)
        assert exported.status_code == 200 and exported.content, exported.text
        assert client.delete(f"/api/v1/admin/places/{place_id}", headers=headers).status_code in (200, 204)

        # 统计查询与日志
        for path in ("/api/v1/admin/statistics/overview", "/api/v1/admin/statistics/contents",
                     "/api/v1/admin/statistics/places", "/api/v1/admin/statistics/access",
                     "/api/v1/admin/statistics/promotion", "/api/v1/admin/logs/operation",
                     "/api/v1/admin/logs/login"):
            response = client.get(path, headers=headers)
            assert response.status_code == 200, f"{path} -> {response.text}"

    print("ADMIN_FLOW_OK")


if __name__ == "__main__":
    main()
