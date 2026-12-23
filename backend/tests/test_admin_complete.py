"""管理后台完整接口覆盖检查：.venv/bin/python tests/test_admin_complete.py"""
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
        # 未登录拒绝
        assert client.get("/api/v1/admin/contents").status_code == 401
        assert client.get("/api/v1/admin/users").status_code == 401

        login = client.post("/api/v1/auth/login", json={
            "account": settings.seed_admin_username,
            "password": settings.seed_admin_password,
            "client": "admin",
        })
        assert login.status_code == 200, login.text
        token = login.json()["data"]["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 管理列表与配置读取覆盖
        read_paths = [
            "/api/v1/admin/disasters", "/api/v1/admin/categories", "/api/v1/admin/contents",
            "/api/v1/admin/content-reviews", "/api/v1/admin/banners", "/api/v1/admin/activities",
            "/api/v1/admin/news", "/api/v1/admin/promo-columns", "/api/v1/admin/place-categories",
            "/api/v1/admin/places", "/api/v1/admin/questions", "/api/v1/admin/exams",
            "/api/v1/admin/quiz-activities", "/api/v1/admin/quiz-attempts",
            "/api/v1/admin/feedbacks", "/api/v1/admin/point-rules", "/api/v1/admin/point-ledgers",
            "/api/v1/admin/badges", "/api/v1/admin/learning-records",
            "/api/v1/admin/competition/ranking", "/api/v1/admin/leaderboard/preview",
            "/api/v1/admin/statistics/overview", "/api/v1/admin/statistics/contents",
            "/api/v1/admin/statistics/quiz", "/api/v1/admin/statistics/places",
            "/api/v1/admin/statistics/access", "/api/v1/admin/statistics/promotion",
            "/api/v1/admin/quiz-scoring-rules", "/api/v1/admin/competition-config",
            "/api/v1/admin/leaderboard/config", "/api/v1/admin/share-config",
            "/api/v1/admin/users", "/api/v1/admin/roles", "/api/v1/admin/menus",
            "/api/v1/admin/configs", "/api/v1/admin/dicts",
            "/api/v1/admin/logs/operation", "/api/v1/admin/logs/login",
            "/api/v1/files",
        ]
        for path in read_paths:
            response = client.get(path, headers=headers)
            assert response.status_code == 200, f"{path} -> {response.status_code} {response.text}"

        # 角色 CRUD
        role = client.post("/api/v1/admin/roles", headers=headers, json={
            "code": f"qa_{suffix}", "name": "测试角色", "description": "complete test",
            "permission_codes": ["statistics:read"],
        })
        assert role.status_code in (200, 201), role.text
        role_id = role.json()["data"]["id"]
        updated = client.put(f"/api/v1/admin/roles/{role_id}", headers=headers, json={"name": "测试角色2"})
        assert updated.status_code == 200, updated.text
        assert client.delete(f"/api/v1/admin/roles/{role_id}", headers=headers).status_code in (200, 204)

        # 字典类型与字典项 CRUD
        dict_res = client.post("/api/v1/admin/dicts", headers=headers, json={
            "code": f"qa_dict_{suffix}", "name": "测试字典", "description": "complete test",
        })
        assert dict_res.status_code in (200, 201), dict_res.text
        dict_id = dict_res.json()["data"]["id"]
        item = client.put(f"/api/v1/admin/dicts/{dict_id}/items", headers=headers, json={
            "items": [{"label": "选项A", "value": "a", "sort_order": 1, "enabled": True}],
        })
        assert item.status_code == 200, item.text
        items = item.json()["data"]["items"]
        assert items, item.text
        item_id = items[0]["id"]
        assert client.delete(f"/api/v1/admin/dicts/{dict_id}/items?item_id={item_id}", headers=headers).status_code in (200, 204)
        assert client.delete(f"/api/v1/admin/dicts/{dict_id}/items", headers=headers).status_code in (200, 204)

        # 统计导出
        export = client.get("/api/v1/admin/statistics/export?format=csv", headers=headers)
        assert export.status_code == 200 and export.content, export.text
        places_export = client.get("/api/v1/admin/places/export", headers=headers)
        assert places_export.status_code == 200 and places_export.content, places_export.text

        # 文件上传、查询、引用与删除
        upload = client.post("/api/v1/files", headers=headers,
                             files={"file": (f"qa-{suffix}.txt", b"admin complete test", "text/plain")},
                             data={"scene": "attachment"})
        assert upload.status_code in (200, 201), upload.text
        file_id = upload.json()["data"]["id"]
        assert client.get(f"/api/v1/files/{file_id}/associations", headers=headers).status_code == 200
        assert client.delete(f"/api/v1/files/{file_id}", headers=headers).status_code in (200, 204)

    print("ADMIN_COMPLETE_OK")


if __name__ == "__main__":
    main()
