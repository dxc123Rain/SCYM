"""统一业务事件模型和进程内事件总线。

生产环境可把 ``EventBus`` 的发布实现替换为 Redis Stream 或 Kafka；业务 Agent
只依赖这里的事件契约，不直接 import 其他 Agent。
"""
from datetime import datetime, timezone
from typing import Any, Callable
from uuid import uuid4

from pydantic import BaseModel, Field


class BusinessEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: f"evt-{uuid4().hex}")
    event_type: str
    schema_version: str = "v1"
    producer: str
    causation_id: str | None = None
    actor_id: str | None = None
    source_system: str = "SCYM"
    object_type: str
    object_id: str
    lot_id: str | None = None
    wafer_id: str | None = None
    equipment_id: str | None = None
    chamber_id: str | None = None
    process_step: str | None = None
    recipe_version: str | None = None
    unit_id: str | None = None
    event_time: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    trace_id: str = Field(default_factory=lambda: f"tr-{uuid4().hex}")
    payload: dict[str, Any] = Field(default_factory=dict)


class EventBus:
    """轻量发布-订阅实现，便于本地演示和单元测试。"""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[Callable[[BusinessEvent], Any]]] = {}

    def subscribe(self, event_type: str, handler: Callable[[BusinessEvent], Any]) -> None:
        self._subscribers.setdefault(event_type, []).append(handler)

    def publish(self, event: BusinessEvent) -> list[Any]:
        return [handler(event) for handler in self._subscribers.get(event.event_type, [])]


event_bus = EventBus()
