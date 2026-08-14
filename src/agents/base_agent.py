"""五大业务 Agent 共用的事件驱动基类。

Agent（智能体，能自主完成一类业务的程序）通过 ``on_event`` 接收业务事件，
再调用 ``run`` 完成一次单元工作。状态按业务对象保存，避免不同批次互相覆盖。
"""
from abc import ABC, abstractmethod
from typing import Any, Callable, Mapping

from pydantic import BaseModel, Field

from src.common.events import BusinessEvent
from src.common.state_store import StateStore


class AgentInput(BaseModel):
    """一次 Agent 工作的输入。"""

    payload: dict[str, Any] = Field(default_factory=dict)
    context: dict[str, Any] | None = None
    user_id: str | None = None


class AgentOutput(BaseModel):
    """所有 Agent 统一输出的结果和四项决策指标。"""

    result: Any = None
    model_confidence: float = 0.0
    data_completeness: float = 0.0
    risk_level: str = "medium"
    auto_execution_eligible: bool = False
    approval_status: str = "not_required"
    evidence: list[str] = Field(default_factory=list)
    explanation: str = ""
    agent: str

    @property
    def confidence(self) -> float:
        """旧接口使用的别名，新接口统一使用 model_confidence。"""
        return self.model_confidence

    def __getitem__(self, key: str) -> Any:
        """兼容旧代码：既可取统一字段，也可直接取 result 中的字段。"""
        if key in type(self).model_fields:
            return getattr(self, key)
        if isinstance(self.result, dict) and key in self.result:
            return self.result[key]
        raise KeyError(key)

    def get(self, key: str, default: Any = None) -> Any:
        try:
            return self[key]
        except KeyError:
            return default


class BaseAgent(ABC):
    """事件驱动 Agent 的最小公共行为。"""

    name: str = "base"
    intent: str = "base"
    state_store: StateStore

    def __init__(self) -> None:
        self.state_store = StateStore()
        self.handlers: Mapping[str, Callable[[BusinessEvent], Any]] = {}
        self._processed_events: set[str] = set()

    def on_event(self, event: BusinessEvent) -> AgentOutput | None:
        """按事件类型分发；重复事件只确认、不重复执行。"""
        if event.event_id in self._processed_events:
            return None
        handler = self.handlers.get(event.event_type)
        if handler is None:
            return None
        output = handler(event)
        # 只有成功处理后才写入幂等集合；异常可由消息队列重试。
        self._processed_events.add(event.event_id)
        return output

    @abstractmethod
    def run(self, input: AgentInput | Any) -> AgentOutput:
        """完成一次单元工作并返回带决策指标的结果。"""
        raise NotImplementedError
