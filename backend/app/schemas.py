"""API 输入输出模型。"""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class ModelOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    disaster_type: str
    version: str
    service: str
    enabled: bool
    params_schema: dict
    params: dict
    config_version: int
    updated_at: datetime


class ModelUpdate(BaseModel):
    params: dict
    params_schema: Optional[dict] = None
    enabled: Optional[bool] = None
    version: Optional[str] = None


class ScenarioCreate(BaseModel):
    name: str
    disaster_type: str = "earthquake"
    model_code: str = ""
    meta: dict = {}
    params: dict = {}


class ScenarioUpdate(BaseModel):
    name: Optional[str] = None
    meta: Optional[dict] = None
    params: Optional[dict] = None
    model_code: Optional[str] = None


class ScenarioOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    disaster_type: str
    model_code: str
    meta: dict
    params: dict
    status: str
    created_at: datetime
    updated_at: datetime


class RunCreate(BaseModel):
    scenario_id: int


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    scenario_id: int
    model_code: str
    model_version: str
    config_version: int
    params_snapshot: dict
    status: str
    progress: int
    stage: str
    error: Optional[str]
    result_dir: str
    created_at: datetime
    started_at: Optional[datetime]
    finished_at: Optional[datetime]


class SnapshotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    step_index: int
    sim_time: str
    files: dict
    indicators: dict
