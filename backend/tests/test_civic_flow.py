"""科普系统 P0 端到端主流程验证。

在 backend 目录执行：.venv/bin/python tests/test_civic_flow.py
覆盖：管理员登录、内容审核发布、公众浏览搜索、场所管理、在线答题评分、
个人中心学习记录、意见反馈、统计查询与文件上传删除。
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


def data_of(resp, expected=(200, 201)):
    assert resp.status_code in expected, (resp.request.url, resp.status_code, resp.text)
    body = resp.json()
    assert body["code"] == "OK", body
    return body["data"]


def main() -> None:
    suffix = uuid.uuid4().hex[:8]
    password = make_test_password("Flow")
    with TestClient(app) as client:
        # 健康检查（既有 + 新别名）
        assert client.get("/health").json()["status"] == "ok"
        health = data_of(client.get("/api/v1/health"))
        assert health["status"] == "ok" and health["database"] == "ok"

        # 既有基线接口未回归
        models = client.get("/api/v1/models").json()
        assert len(models) >= 3
        scenarios = client.get("/api/v1/scenarios").json()
        assert isinstance(scenarios, list)

        admin_tokens = data_of(
            client.post(
                "/api/v1/auth/login",
                json={
                    "account": settings.seed_admin_username,
                    "password": settings.seed_admin_password,
                    "client": "admin",
                },
            )
        )
        admin = {"Authorization": f"Bearer {admin_tokens['access_token']}"}

        # 公众端浏览与搜索
        home = data_of(client.get("/api/v1/public/home"))
        assert home["banners"] is not None and home["disasters"]
        disasters = data_of(client.get("/api/v1/public/disasters"))
        assert any(d["code"] == "earthquake" for d in disasters)
        contents = data_of(client.get("/api/v1/public/contents"))
        assert contents["total"] >= 1

        # 内容创建 -> 送审 -> 审核通过 -> 下架 -> 删除
        content = data_of(
            client.post(
                "/api/v1/admin/contents",
                headers=admin,
                json={
                    "title": f"端到端测试内容-{suffix}",
                    "summary": "自动化验证摘要",
                    "body": "<p>正文内容</p>",
                    "disaster_id": 1,
                    "category_id": 1,
                    "content_type": "article",
                },
            ),
            expected=(201,),
        )
        cid = content["id"]
        assert content["status"] == "draft"
        data_of(
            client.post(
                f"/api/v1/admin/contents/{cid}/submit-review",
                headers=admin,
                json={"comment": "请审核"},
            )
        )
        reviewed = data_of(
            client.patch(
                f"/api/v1/admin/contents/{cid}/review",
                headers=admin,
                json={"action": "approve", "comment": "通过"},
            )
        )
        assert reviewed["status"] == "published"
        assert any(
            item["id"] == cid
            for item in data_of(
                client.get("/api/v1/public/search", params={"q": f"端到端测试内容-{suffix}"})
            )["items"]
        )
        data_of(
            client.patch(
                f"/api/v1/admin/contents/{cid}/status",
                headers=admin,
                json={"status": "offline"},
            )
        )
        deleted = client.delete(f"/api/v1/admin/contents/{cid}", headers=admin)
        assert deleted.status_code == 204

        # 场所创建与发布、附近查询、导入导出
        place = data_of(
            client.post(
                "/api/v1/admin/places",
                headers=admin,
                json={
                    "name": f"端到端测试场所-{suffix}",
                    "address": "测试路 1 号",
                    "longitude": 116.41,
                    "latitude": 39.91,
                    "category_id": 1,
                    "disaster_id": 1,
                    "capacity": 120,
                },
            ),
            expected=(201,),
        )
        pid = place["id"]
        assert data_of(
            client.patch(
                f"/api/v1/admin/places/{pid}/status",
                headers=admin,
                json={"status": "published"},
            )
        )["status"] == "published"
        nearby = data_of(
            client.get("/api/v1/public/places/nearby", params={"lat": 39.91, "lng": 116.41})
        )
        assert any(item["id"] == pid for item in nearby["items"])
        csv_text = f"name,address,longitude,latitude\n导入场所-{suffix},导入路 {suffix},116.5,39.8\n"
        imported = data_of(
            client.post(
                "/api/v1/admin/places/import",
                headers={**admin, "Idempotency-Key": f"import-{suffix}"},
                files={"file": ("places.csv", csv_text, "text/csv")},
            )
        )
        assert imported["success_count"] == 1
        exported = client.get("/api/v1/admin/places/export", headers=admin)
        assert exported.status_code == 200 and "text/csv" in exported.headers["content-type"]

        # 题目 -> 试卷 -> 答题活动 -> 公众答题评分
        question = data_of(
            client.post(
                "/api/v1/admin/questions",
                headers=admin,
                json={
                    "disaster_id": 1,
                    "question_type": "single",
                    "stem": f"地震发生时首先应该做什么？{suffix}",
                    "options": [
                        {"id": 1, "key": "A", "text": "就近避险"},
                        {"id": 2, "key": "B", "text": "乘电梯下楼"},
                    ],
                    "answer": [1],
                    "analysis": "就近躲避并保护头部。",
                    "difficulty": "easy",
                    "score": 10,
                    "enabled": True,
                },
            ),
            expected=(201,),
        )
        qid = question["id"]
        exam = data_of(
            client.post(
                "/api/v1/admin/exams",
                headers=admin,
                json={
                    "title": f"端到端测试试卷-{suffix}",
                    "description": "测试试卷",
                    "question_ids": [qid],
                    "pass_score": 10,
                    "duration_minutes": 10,
                },
            ),
            expected=(201,),
        )
        activity = data_of(
            client.post(
                "/api/v1/admin/quiz-activities",
                headers=admin,
                json={
                    "exam_id": exam["id"],
                    "title": f"端到端测试答题-{suffix}",
                    "description": "活动说明",
                    "cover_url": "",
                    "start_at": "2026-01-01T00:00:00",
                    "end_at": "2026-12-31T23:59:59",
                    "max_attempts": 1,
                    "pass_score": 10,
                },
            ),
            expected=(201,),
        )
        aid = activity["id"]
        data_of(
            client.patch(
                f"/api/v1/admin/quiz-activities/{aid}/status",
                headers=admin,
                json={"status": "published"},
            )
        )
        public_activities = data_of(client.get("/api/v1/public/quiz/activities"))
        assert any(item["id"] == aid for item in public_activities["items"])
        detail = data_of(client.get(f"/api/v1/public/quiz/activities/{aid}"))
        assert detail["questions"][0]["id"] == qid
        assert "answer" not in detail["questions"][0]
        assert detail["duration_minutes"] == 10

        # 注册公众账号并登录
        phone = "138" + str(uuid.uuid4().int)[-8:]
        username = f"flow_{suffix}"
        registered = data_of(
            client.post(
                "/api/v1/auth/register",
                json={
                    "username": username,
                    "password": password,
                    "phone": phone,
                    "nickname": "流程测试用户",
                },
            ),
            expected=(201,),
        )
        assert registered["username"] == username
        user_tokens = data_of(
            client.post(
                "/api/v1/auth/login",
                json={"account": username, "password": password},
            )
        )
        user = {"Authorization": f"Bearer {user_tokens['access_token']}"}

        attempt = data_of(
            client.post(
                "/api/v1/public/quiz/attempts",
                headers={**user, "Idempotency-Key": f"attempt-{suffix}"},
                json={"activity_id": aid, "answers": [{"question_id": qid, "option_ids": [1]}]},
            )
        )
        assert attempt["score"] == 10 and attempt["correct_count"] == 1 and attempt["passed"] is True
        attempt_id = attempt["id"]
        fetched = data_of(client.get(f"/api/v1/public/quiz/attempts/{attempt_id}", headers=user))
        assert fetched["id"] == attempt_id
        records = data_of(client.get("/api/v1/public/quiz/records", headers=user))
        assert records["total"] >= 1

        # 公开答题排名：最佳成绩、本人标识与匿名访问
        ranking = data_of(client.get(f"/api/v1/public/quiz/activities/{aid}/ranking", headers=user))
        assert ranking["total_participants"] == 1
        assert ranking["items"][0]["rank"] == 1 and ranking["items"][0]["score"] == 10
        assert ranking["items"][0]["is_me"] is True
        assert ranking["me"]["rank"] == 1
        anonymous_ranking = data_of(client.get(f"/api/v1/public/quiz/activities/{aid}/ranking"))
        assert anonymous_ranking["items"][0]["is_me"] is False
        assert anonymous_ranking["me"] is None

        # 个人中心与学习记录
        profile = data_of(client.get("/api/v1/public/profile", headers=user))
        assert profile["username"] == username
        data_of(client.patch("/api/v1/public/profile", headers=user, json={"nickname": "新昵称"}))
        data_of(
            client.post(
                "/api/v1/public/learning-records",
                headers=user,
                json={"content_id": 1, "duration_seconds": 60, "progress": 80},
            )
        )
        records = data_of(client.get("/api/v1/public/learning-records", headers=user))
        assert records["total"] >= 1

        # 意见反馈提交与后台处理
        feedback = data_of(
            client.post(
                "/api/v1/public/feedback",
                headers={**user, "Idempotency-Key": f"feedback-{suffix}"},
                json={
                    "type": "bug",
                    "title": f"流程测试反馈-{suffix}",
                    "content": "页面提示需要调整",
                    "contact": phone,
                },
            )
        )
        fid = feedback["id"]
        assert data_of(client.get(f"/api/v1/public/feedback/{fid}", headers=user))["id"] == fid
        admin_feedbacks = data_of(client.get("/api/v1/admin/feedbacks", headers=admin))
        assert any(item["id"] == fid for item in admin_feedbacks["items"])
        handled = data_of(
            client.patch(
                f"/api/v1/admin/feedbacks/{fid}",
                headers=admin,
                json={"status": "resolved", "reply": "已处理"},
            )
        )
        assert handled["status"] == "resolved"

        # 统计
        overview = data_of(client.get("/api/v1/admin/statistics/overview", headers=admin))
        assert overview["content_total"] >= 1 and overview["quiz_attempt_total"] >= 1
        for path in (
            "/api/v1/admin/statistics/contents",
            "/api/v1/admin/statistics/quiz",
            "/api/v1/admin/statistics/places",
            "/api/v1/admin/logs/operation",
            "/api/v1/admin/logs/login",
        ):
            data_of(client.get(path, headers=admin))
        exported_stats = client.get("/api/v1/admin/statistics/export?format=csv", headers=admin)
        assert exported_stats.status_code == 200 and "text/csv" in exported_stats.headers["content-type"]

        # 文件上传、元数据读取与逻辑删除
        uploaded = data_of(
            client.post(
                "/api/v1/files",
                headers=admin,
                files={"file": ("flow.txt", b"natdis flow test", "text/plain")},
            ),
            expected=(201,),
        )
        file_id = uploaded["id"]
        assert uploaded["url"].startswith("/files/") and uploaded["sha256"]
        meta = data_of(client.get(f"/api/v1/files/{file_id}", headers=admin))
        assert meta["filename"] == "flow.txt"
        removed = client.delete(f"/api/v1/files/{file_id}", headers=admin)
        assert removed.status_code == 204

        print("CIVIC_FLOW_OK")


if __name__ == "__main__":
    main()
