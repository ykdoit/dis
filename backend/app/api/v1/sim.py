"""推演运行接口。提交即落库 + 后台执行，前端只做轮询。"""
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models.entities import ModelRegistry, Scenario, SimRun, SimSnapshot
from app.schemas import RunCreate, RunOut, SnapshotOut
from app.tasks.runner import execute_run

router = APIRouter(prefix="/sim", tags=["sim"])


@router.get("/runs", response_model=list[RunOut])
def list_runs(scenario_id: Optional[int] = None, db: Session = Depends(get_db)):
    query = db.query(SimRun)
    if scenario_id is not None:
        query = query.filter(SimRun.scenario_id == scenario_id)
    return query.order_by(SimRun.created_at.desc()).limit(50).all()


@router.post("/runs", response_model=RunOut, status_code=201)
def create_run(payload: RunCreate, background: BackgroundTasks, db: Session = Depends(get_db)):
    scenario = db.get(Scenario, payload.scenario_id)
    if scenario is None:
        raise HTTPException(status_code=404, detail="情景不存在")

    model = db.query(ModelRegistry).filter_by(code=scenario.model_code).first()
    if model is None:
        model = (
            db.query(ModelRegistry)
            .filter_by(disaster_type=scenario.disaster_type, enabled=True)
            .first()
        )
    if model is None:
        raise HTTPException(status_code=400, detail="该灾种没有可用的模型，请先在模型配置中启用")

    merged_params = {**(model.params or {}), **(scenario.params or {})}
    run = SimRun(
        id=str(uuid4()),
        scenario_id=scenario.id,
        model_code=model.code,
        model_version=model.version,
        config_version=model.config_version,
        params_snapshot={"meta": scenario.meta or {}, "params": merged_params},
        status="pending",
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    background.add_task(execute_run, run.id)
    return run


@router.get("/runs/{run_id}", response_model=RunOut)
def get_run(run_id: str, db: Session = Depends(get_db)):
    run = db.get(SimRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="推演任务不存在")
    return run


@router.get("/runs/{run_id}/snapshots", response_model=list[SnapshotOut])
def list_snapshots(run_id: str, db: Session = Depends(get_db)):
    return (
        db.query(SimSnapshot)
        .filter_by(run_id=run_id)
        .order_by(SimSnapshot.step_index)
        .all()
    )


@router.post("/runs/{run_id}/cancel", response_model=RunOut)
def cancel_run(run_id: str, db: Session = Depends(get_db)):
    """排队中的任务直接取消；已开始的由执行器在下一步检查。"""
    run = db.get(SimRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="推演任务不存在")
    if run.status in ("success", "failed", "cancelled"):
        return run
    run.status = "cancelled"
    run.stage = "已取消"
    db.commit()
    db.refresh(run)
    return run
