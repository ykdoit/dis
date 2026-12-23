"""初始化数据：内置模型注册项 + 重启后修复悬挂任务状态。"""
from app.core.db import SessionLocal
from app.core.utils import utcnow
from app.models.entities import ModelRegistry, SimRun

DEFAULT_MODELS = [
    {
        "code": "earthquake_demo",
        "name": "地震影响场与建筑破坏",
        "disaster_type": "earthquake",
        "version": "1.0.0",
        "params": {"magnitude": 6.5, "depth_km": 10, "steps": 12, "step_minutes": 30},
        "params_schema": {
            "magnitude": {"label": "震级", "type": "number", "min": 3, "max": 9, "step": 0.1},
            "depth_km": {"label": "震源深度(km)", "type": "number", "min": 0, "max": 60, "step": 1},
            "steps": {"label": "推演步数", "type": "integer", "min": 3, "max": 60},
            "step_minutes": {"label": "步长(分钟)", "type": "integer", "min": 5, "max": 240},
        },
    },
    {
        "code": "flood_demo",
        "name": "洪涝淹没",
        "disaster_type": "flood",
        "version": "1.0.0",
        "params": {"rainfall_mm": 180, "steps": 12, "step_minutes": 30},
        "params_schema": {
            "rainfall_mm": {"label": "过程雨量(mm)", "type": "number", "min": 10, "max": 800},
            "steps": {"label": "推演步数", "type": "integer", "min": 3, "max": 60},
            "step_minutes": {"label": "步长(分钟)", "type": "integer", "min": 5, "max": 240},
        },
    },
    {
        "code": "typhoon_demo",
        "name": "台风影响",
        "disaster_type": "typhoon",
        "version": "1.0.0",
        "params": {"max_wind": 42, "steps": 12, "step_minutes": 30},
        "params_schema": {
            "max_wind": {"label": "最大风力(m/s)", "type": "number", "min": 10, "max": 70},
            "steps": {"label": "推演步数", "type": "integer", "min": 3, "max": 60},
            "step_minutes": {"label": "步长(分钟)", "type": "integer", "min": 5, "max": 240},
        },
    },
]


def seed_models(db) -> None:
    for item in DEFAULT_MODELS:
        if db.query(ModelRegistry).filter_by(code=item["code"]).first():
            continue
        db.add(ModelRegistry(service="local:demo", **item))
    db.commit()


def seed_scenarios(db) -> None:
    """首次启动给两条可用的示例情景，避免前端打开是空列表。"""
    from app.models.entities import Scenario

    if db.query(Scenario).first() is not None:
        return
    db.add_all(
        [
            Scenario(
                name="某区 6.5 级地震桌面推演",
                disaster_type="earthquake",
                model_code="earthquake_demo",
                meta={"center": [116.4, 39.9], "occur_time": "2026-12-23 08:00"},
                params={},
                status="draft",
            ),
            Scenario(
                name="某流域 24 小时暴雨洪涝",
                disaster_type="flood",
                model_code="flood_demo",
                meta={"center": [116.4, 39.9], "occur_time": "2026-12-23 08:00"},
                params={},
                status="draft",
            ),
        ]
    )
    db.commit()


def recover_runs(db) -> None:
    """服务重启后，未完成的运行一律置为失败，避免前端看到永久 running。"""
    stale = db.query(SimRun).filter(SimRun.status.in_(["pending", "running"])).all()
    for run in stale:
        run.status = "failed"
        run.error = "服务重启，任务中断，请重新提交"
        run.stage = "已中断"
        run.finished_at = utcnow()
    db.commit()


def bootstrap() -> None:
    db = SessionLocal()
    try:
        seed_models(db)
        seed_scenarios(db)
        from app.services.civic_seed import seed_civic

        seed_civic(db)
        recover_runs(db)
    finally:
        db.close()
