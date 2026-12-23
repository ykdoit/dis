"""任务执行器：进程内信号量限流 + 状态落库。不用队列，但状态机完整。

说明：uvicorn 必须单 worker 运行（一期约定），否则 BackgroundTasks 与进程内信号量会失效。
"""
import asyncio
from typing import Optional

from app.core.config import settings
from app.core.db import SessionLocal
from app.core.storage import file_store
from app.core.utils import utcnow
from app.engine.base import ModelContext
from app.engine.registry import resolve
from app.models.entities import Scenario, SimRun, SimSnapshot

_semaphore: Optional[asyncio.Semaphore] = None


def _get_semaphore() -> asyncio.Semaphore:
    global _semaphore
    if _semaphore is None:
        _semaphore = asyncio.Semaphore(max(1, settings.max_concurrent_runs))
    return _semaphore


def _fail(db, run: Optional[SimRun], message: str) -> None:
    if run is None:
        return
    run.status = "failed"
    run.error = message[:500]
    run.stage = "失败"
    run.finished_at = utcnow()
    db.commit()


async def execute_run(run_id: str) -> None:
    async with _get_semaphore():
        db = SessionLocal()
        try:
            run = db.get(SimRun, run_id)
            if run is None or run.status == "cancelled":
                return

            run.status = "running"
            run.started_at = utcnow()
            run.stage = "初始化"
            db.commit()

            scenario = db.get(Scenario, run.scenario_id)
            adapter = resolve(run.model_code) or resolve("demo")
            if adapter is None:
                _fail(db, run, "未找到可用的模型适配器")
                return

            ctx = ModelContext(
                run_id=run.id,
                disaster_type=scenario.disaster_type if scenario else "",
                meta=run.params_snapshot.get("meta", {}),
                params=run.params_snapshot.get("params", {}),
                storage=file_store,
            )

            def progress(stage: str, percent: int) -> None:
                run.stage = stage
                run.progress = min(percent, 99)
                db.commit()

            result = adapter.run(ctx, progress)

            for snap in result.snapshots:
                db.add(
                    SimSnapshot(
                        run_id=run.id,
                        step_index=snap.step_index,
                        sim_time=snap.sim_time,
                        files=snap.files,
                        indicators=snap.indicators,
                    )
                )
            run.result_dir = f"runs/{run.id}"
            run.status = "success"
            run.progress = 100
            run.stage = "完成"
            run.finished_at = utcnow()
            db.commit()
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            _fail(db, db.get(SimRun, run_id), f"{type(exc).__name__}: {exc}")
        finally:
            db.close()
