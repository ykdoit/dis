"""端到端冒烟测试：启动应用（含建表与种子数据），走完 建情景→提交推演→轮询→取快照 全链路。

用法：在 backend 目录下  .venv/bin/python tests/smoke.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _test_env import prepare_test_env

prepare_test_env()

from fastapi.testclient import TestClient

from app.main import app


def main() -> None:
    db_file = Path("data/natdis.db")
    with TestClient(app) as client:
        assert client.get("/health").json()["status"] == "ok"

        models = client.get("/api/v1/models").json()
        assert len(models) >= 3, models
        print("models:", [m["code"] for m in models])

        scenarios = client.get("/api/v1/scenarios").json()
        assert scenarios, "示例情景未生成"
        print("scenarios:", [(s["id"], s["name"]) for s in scenarios])

        created = client.post(
            "/api/v1/scenarios",
            json={
                "name": "冒烟-地震",
                "disaster_type": "earthquake",
                "model_code": "earthquake_demo",
                "meta": {"center": [116.4, 39.9]},
                "params": {"magnitude": 6.8, "steps": 5},
            },
        )
        assert created.status_code == 201, created.text
        scenario_id = created.json()["id"]

        run_resp = client.post("/api/v1/sim/runs", json={"scenario_id": scenario_id})
        assert run_resp.status_code == 201, run_resp.text
        run_id = run_resp.json()["id"]
        print("run submitted:", run_id)

        final = None
        for _ in range(60):
            final = client.get(f"/api/v1/sim/runs/{run_id}").json()
            if final["status"] in ("success", "failed", "cancelled"):
                break
            time.sleep(0.5)
        print("final:", final["status"], final["progress"], final["stage"], final.get("error"))
        assert final["status"] == "success", final

        snaps = client.get(f"/api/v1/sim/runs/{run_id}/snapshots").json()
        assert len(snaps) == 5, len(snaps)
        print("snapshots:", [(s["sim_time"], s["indicators"].get("影响半径_km")) for s in snaps])

        first_url = snaps[0]["files"]["result"]
        file_resp = client.get(first_url)
        assert file_resp.status_code == 200, file_resp.status_code
        print("result file served:", first_url, len(file_resp.content), "bytes")

        patch = client.patch(
            "/api/v1/models/earthquake_demo",
            json={"params": {**models[0]["params"], "magnitude": 7.0}},
        )
        assert patch.status_code == 200 and patch.json()["config_version"] >= 2, patch.text
        print("model config_version:", patch.json()["config_version"])

        gone = client.post("/api/v1/sim/runs", json={"scenario_id": 999999})
        assert gone.status_code == 404
        print("SMOKE_OK")


if __name__ == "__main__":
    main()
