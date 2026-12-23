"""模型注册与参数配置接口。改参数后 config_version 自增，用于追溯。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models.entities import ModelRegistry
from app.schemas import ModelOut, ModelUpdate

router = APIRouter(prefix="/models", tags=["models"])


@router.get("", response_model=list[ModelOut])
def list_models(db: Session = Depends(get_db)):
    return db.query(ModelRegistry).order_by(ModelRegistry.id).all()


@router.get("/{code}", response_model=ModelOut)
def get_model(code: str, db: Session = Depends(get_db)):
    model = db.query(ModelRegistry).filter_by(code=code).first()
    if model is None:
        raise HTTPException(status_code=404, detail="模型不存在")
    return model


@router.patch("/{code}", response_model=ModelOut)
def update_model(code: str, payload: ModelUpdate, db: Session = Depends(get_db)):
    model = db.query(ModelRegistry).filter_by(code=code).first()
    if model is None:
        raise HTTPException(status_code=404, detail="模型不存在")
    model.params = payload.params
    if payload.params_schema is not None:
        model.params_schema = payload.params_schema
    if payload.enabled is not None:
        model.enabled = payload.enabled
    if payload.version:
        model.version = payload.version
    model.config_version += 1
    db.commit()
    db.refresh(model)
    return model


@router.delete("/{code}", status_code=204)
def disable_model(code: str, db: Session = Depends(get_db)):
    """停用而不是物理删除，保留历史运行的引用。"""
    model = db.query(ModelRegistry).filter_by(code=code).first()
    if model is None:
        raise HTTPException(status_code=404, detail="模型不存在")
    model.enabled = False
    db.commit()
