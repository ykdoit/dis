"""适配器注册表：新增灾种模型 = 新写一个 adapter 并注册进来，主系统其余代码不动。"""
from typing import Optional

from app.engine.adapters.demo import DemoAdapter
from app.engine.base import ModelAdapter

_ADAPTERS: dict[str, ModelAdapter] = {"demo": DemoAdapter()}


def register(adapter: ModelAdapter) -> None:
    _ADAPTERS[adapter.code] = adapter


def resolve(code: Optional[str]) -> Optional[ModelAdapter]:
    if not code:
        return None
    return _ADAPTERS.get(code)
