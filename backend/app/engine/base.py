"""模型适配器统一契约。任何灾种模型（本机计算或远程服务）都实现这一套接口。"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Callable

from app.core.storage import LocalFileStore


@dataclass
class ModelContext:
    run_id: str
    disaster_type: str
    meta: dict
    params: dict
    storage: LocalFileStore


@dataclass
class SnapshotData:
    step_index: int
    sim_time: str
    files: dict = field(default_factory=dict)
    indicators: dict = field(default_factory=dict)


@dataclass
class RunResult:
    snapshots: list[SnapshotData] = field(default_factory=list)
    files: dict = field(default_factory=dict)


ProgressFn = Callable[[str, int], None]


class ModelAdapter(ABC):
    code: str = ""
    disaster_type: str = "*"

    @abstractmethod
    def run(self, ctx: ModelContext, progress: ProgressFn) -> RunResult:
        """执行一次推演，通过 progress(stage, percent) 汇报进度。"""
