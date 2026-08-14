"""交互与编排层：查询路由，不拥有生产决策权。"""
from typing import Any

from src.agents.base_agent import AgentInput
from src.agents.diagnosis import DiagnosisAgent
from src.agents.improve import ImproveAgent
from src.agents.monitor import MonitorAgent
from src.agents.trace import TraceAgent
from src.agents.yield_agent import YieldAgent
from src.common.events import event_bus


AGENTS = {
    "defect": DiagnosisAgent(),
    "anomaly": MonitorAgent(),
    "yield": YieldAgent(),
    "improve": ImproveAgent(),
    "trace": TraceAgent(),
}

# 统一注册订阅关系：Agent 之间只看到事件类型，不互相直接调用。
event_bus.subscribe("quality_hold_requested", AGENTS["trace"].on_event)
event_bus.subscribe("quality_release_approved", AGENTS["trace"].on_event)
event_bus.subscribe("yield_anomaly_confirmed", AGENTS["improve"].on_event)
event_bus.subscribe("approval_granted", AGENTS["improve"].on_event)
event_bus.subscribe("approval_rejected", AGENTS["improve"].on_event)
event_bus.subscribe("effect_evaluated", AGENTS["improve"].on_event)
event_bus.subscribe("inspection_done", AGENTS["yield"].on_event)


def detect_intent(message: str) -> str:
    text = message.lower()
    if any(word in text for word in ("缺陷", "晶圆图", "检测", "测试")):
        return "defect"
    if any(word in text for word in ("设备", "报警", "参数", "spc")):
        return "anomaly"
    if any(word in text for word in ("良率", "根因", "贡献")):
        return "yield"
    if any(word in text for word in ("变更", "实验", "工艺改善", "回退")):
        return "improve"
    if any(word in text for word in ("批次", "流转", "出货", "追溯")):
        return "trace"
    return "qa"


def route_query(intent: str, payload: dict[str, Any]) -> Any:
    agent = AGENTS.get(intent)
    if agent is None:
        return {"intent": "qa", "answer": "请提供要查询的业务对象或指标。"}
    return agent.run(AgentInput(payload=payload))
