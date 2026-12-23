"""管理后台扩展接口回归测试：.venv/bin/python tests/test_admin_ext.py"""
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
            "account": settings.seed_admin_username, "password": settings.seed_admin_password, "client": "admin",
        })
        assert login.status_code == 200, login.text
        token = login.json()["data"]["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 资讯公告：创建、查询、发布、公开端可见、删除
        news = client.post("/api/v1/admin/news", headers=headers, json={
            "title": f"测试公告-{suffix}", "summary": "自动化测试", "content": "正文", "status": "draft",
        })
        assert news.status_code == 201, news.text
        news_id = news.json()["data"]["id"]
        published = client.patch(f"/api/v1/admin/news/{news_id}/status", headers=headers, json={"status": "published"})
        assert published.status_code == 200 and published.json()["data"]["status"] == "published"
        public_news = client.get("/api/v1/public/news?page=1&page_size=50")
        assert public_news.status_code == 200
        assert any(item["id"] == news_id for item in public_news.json()["data"]["items"])

        # 宣传栏目
        column = client.post("/api/v1/admin/promo-columns", headers=headers, json={
            "code": f"col_{suffix}", "name": "测试栏目", "sort_order": 1,
        })
        assert column.status_code == 201, column.text
        column_id = column.json()["data"]["id"]
        assert client.get("/api/v1/public/promo-columns").status_code == 200
        updated = client.put(f"/api/v1/admin/promo-columns/{column_id}", headers=headers, json={"name": "改名栏目"})
        assert updated.status_code == 200 and updated.json()["data"]["name"] == "改名栏目"

        # 避难场所审核流
        place = client.post("/api/v1/admin/places", headers=headers, json={
            "name": f"测试场所-{suffix}", "address": "测试地址", "longitude": 116.4, "latitude": 39.9,
        })
        assert place.status_code == 201, place.text
        place_id = place.json()["data"]["id"]
        submit = client.post(f"/api/v1/admin/places/{place_id}/submit-review", headers=headers)
        assert submit.status_code == 200 and submit.json()["data"]["status"] == "pending_review", submit.text
        review = client.post(f"/api/v1/admin/places/{place_id}/review", headers=headers,
                             json={"decision": "approve", "comment": "通过"})
        assert review.status_code == 200 and review.json()["data"]["status"] == "published", review.text
        op = client.patch(f"/api/v1/admin/places/{place_id}/operation-status", headers=headers,
                          json={"status": "closed"})
        assert op.status_code == 200 and op.json()["data"]["operation_status"] == "closed", op.text
        reviews = client.get(f"/api/v1/admin/places/{place_id}/reviews", headers=headers)
        assert reviews.status_code == 200 and len(reviews.json()["data"]) >= 1

        # 分类更新与排序
        categories = client.get("/api/v1/admin/place-categories", headers=headers)
        assert categories.status_code == 200
        if categories.json()["data"]:
            cid = categories.json()["data"][0]["id"]
            assert client.put(f"/api/v1/admin/place-categories/{cid}", headers=headers,
                              json={"name": "分类改名", "sort_order": 3}).status_code == 200
            assert client.post("/api/v1/admin/place-categories/reorder", headers=headers,
                               json={"ids": [cid]}).status_code == 200

        # 答题记录列表与导出
        attempts = client.get("/api/v1/admin/quiz-attempts?page=1&page_size=10", headers=headers)
        assert attempts.status_code == 200, attempts.text
        export = client.get("/api/v1/admin/quiz-attempts/export", headers=headers)
        assert export.status_code == 200 and "activity_id" in export.text

        # 积分规则与人工调整
        rule = client.post("/api/v1/admin/point-rules", headers=headers, json={
            "code": f"rule_{suffix}", "name": "测试规则", "event": "manual", "points": 5,
        })
        assert rule.status_code == 201, rule.text
        rule_id = rule.json()["data"]["id"]
        users = client.get("/api/v1/admin/users?page=1&page_size=5", headers=headers)
        assert users.status_code == 200
        user_id = users.json()["data"]["items"][0]["id"]
        ledger = client.post("/api/v1/admin/point-ledgers/adjust", headers=headers, json={
            "user_id": user_id, "points": 10, "reason": "测试", "rule_id": rule_id,
        })
        assert ledger.status_code == 200, ledger.text
        assert ledger.json()["data"]["balance"] >= 0
        assert client.get("/api/v1/admin/point-ledgers?page=1&page_size=10", headers=headers).status_code == 200

        # 徽章与授予
        badge = client.post("/api/v1/admin/badges", headers=headers, json={
            "code": f"badge_{suffix}", "name": "测试徽章",
        })
        assert badge.status_code == 201, badge.text
        badge_id = badge.json()["data"]["id"]
        grant = client.post(f"/api/v1/admin/badges/{badge_id}/grant", headers=headers, json={"user_id": user_id})
        assert grant.status_code == 201, grant.text
        assert client.get(f"/api/v1/admin/badges/{badge_id}/grants", headers=headers).status_code == 200
        assert client.delete(f"/api/v1/admin/badges/{badge_id}/grant/{user_id}", headers=headers).status_code == 204

        # 反馈分页与处理
        feedbacks = client.get("/api/v1/admin/feedbacks?page=1&page_size=10", headers=headers)
        assert feedbacks.status_code == 200, feedbacks.text

        # 分享配置读写
        share = client.put("/api/v1/admin/share-config", headers=headers, json={"title": "测试分享标题"})
        assert share.status_code == 200 and share.json()["data"]["title"] == "测试分享标题"
        assert client.get("/api/v1/admin/share-config", headers=headers).status_code == 200

        # 学习记录、用户详情关联信息
        learning = client.get("/api/v1/admin/learning-records?page=1&page_size=10", headers=headers)
        assert learning.status_code == 200, learning.text
        assert "items" in learning.json()["data"]
        user_detail = client.get(f"/api/v1/admin/users/{user_id}", headers=headers)
        assert user_detail.status_code == 200, user_detail.text
        assert {"learning_records", "quiz_attempts", "feedbacks", "summary"} <= set(user_detail.json()["data"].keys())

        # 评分规则、竞赛配置与排行
        scoring = client.put("/api/v1/admin/quiz-scoring-rules", headers=headers,
                             json={"multiple": "per_correct", "allow_partial": True})
        assert scoring.status_code == 200 and scoring.json()["data"]["multiple"] == "per_correct", scoring.text
        bad_scoring = client.put("/api/v1/admin/quiz-scoring-rules", headers=headers, json={"multiple": "bad"})
        assert bad_scoring.status_code == 400
        comp = client.put("/api/v1/admin/competition-config", headers=headers,
                          json={"enabled": True, "activity_ids": [], "rank_limit": 20})
        assert comp.status_code == 200 and comp.json()["data"]["enabled"] is True, comp.text
        assert client.get("/api/v1/admin/competition/ranking?limit=10", headers=headers).status_code == 200

        # 排行榜配置与预览
        board = client.put("/api/v1/admin/leaderboard/config", headers=headers, json={"dimension": "points", "limit": 10})
        assert board.status_code == 200 and board.json()["data"]["dimension"] == "points", board.text
        preview = client.get("/api/v1/admin/leaderboard/preview?dimension=points&limit=10", headers=headers)
        assert preview.status_code == 200 and preview.json()["data"]["dimension"] == "points", preview.text

        # 场所分类容量/级别及删除保护
        cat = client.post("/api/v1/admin/place-categories", headers=headers, json={
            "code": f"cat_{suffix}", "name": "测试分类", "capacity": 100, "level": "A",
        })
        assert cat.status_code == 201 and cat.json()["data"]["capacity"] == 100, cat.text
        cat_id = cat.json()["data"]["id"]
        updated_cat = client.put(f"/api/v1/admin/place-categories/{cat_id}", headers=headers,
                                 json={"capacity": 200, "level": "B"})
        assert updated_cat.status_code == 200 and updated_cat.json()["data"]["capacity"] == 200, updated_cat.text
        assert client.delete(f"/api/v1/admin/place-categories/{cat_id}", headers=headers).status_code == 204

        # 未登录访问管理接口必须被拒绝
        assert client.get("/api/v1/admin/learning-records").status_code == 401
        assert client.put("/api/v1/admin/leaderboard/config", json={"limit": 5}).status_code == 401

        # 公开埋点与统计
        ev = client.post("/api/v1/public/events/promotion", json={
            "event_type": "view", "target_type": "banner", "target_id": 1,
        })
        assert ev.status_code == 201, ev.text
        ac = client.post("/api/v1/public/events/access", json={
            "path": "/", "page": "home", "source": "test", "duration_ms": 120,
        })
        assert ac.status_code == 201, ac.text
        assert client.get("/api/v1/admin/statistics/promotion?days=30", headers=headers).status_code == 200
        access_stats = client.get("/api/v1/admin/statistics/access?days=30", headers=headers)
        assert access_stats.status_code == 200 and access_stats.json()["data"]["total"] >= 1

        # 清理测试创建的数据
        assert client.delete(f"/api/v1/admin/news/{news_id}", headers=headers).status_code == 204
        assert client.delete(f"/api/v1/admin/promo-columns/{column_id}", headers=headers).status_code == 204
        assert client.delete(f"/api/v1/admin/places/{place_id}", headers=headers).status_code == 204

    print("ADMIN_EXT_OK")


if __name__ == "__main__":
    main()
