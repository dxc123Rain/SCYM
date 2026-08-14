"""按业务实例保存状态的最小实现。

生产环境应替换为 MySQL/Redis 持久化实现；接口保持不变。
"""
from threading import RLock
from typing import Any


class StateStore:
    def __init__(self) -> None:
        self._values: dict[str, dict[str, Any]] = {}
        self._lock = RLock()

    def get(self, object_id: str, default: dict[str, Any] | None = None) -> dict[str, Any]:
        with self._lock:
            return dict(self._values.get(object_id, default or {}))

    def put(self, object_id: str, state: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._values[object_id] = dict(state)
            return dict(state)

    def update(self, object_id: str, **values: Any) -> dict[str, Any]:
        state = self.get(object_id)
        state.update(values)
        return self.put(object_id, state)
