"""制程与设备健康监控 Agent。"""
from src.agents.base_agent import AgentInput, AgentOutput, BaseAgent
from src.common.decision_scorer import score
from src.common.events import BusinessEvent, event_bus


class MonitorAgent(BaseAgent):
    name = "monitor"
    intent = "anomaly"

    def __init__(self) -> None:
        super().__init__()
        self.handlers = {"parameter_snapshot": self._handle_snapshot}

    def _handle_snapshot(self, event: BusinessEvent) -> AgentOutput:
        output = self.run(AgentInput(payload=event.payload, user_id=event.actor_id))
        if output.result.get("status") == "critical":
            event_bus.publish(BusinessEvent(
                event_type="equipment_anomaly",
                producer=self.name,
                causation_id=event.event_id,
                actor_id=event.actor_id,
                object_type=event.object_type,
                object_id=event.object_id,
                equipment_id=event.equipment_id,
                trace_id=event.trace_id,
                payload=output.result,
            ))
        return output

    def run(self, input: AgentInput) -> AgentOutput:
        params = input.payload.get("parameters", input.payload)
        anomalies = []
        limits = input.payload.get("limits", {})
        for name, value in params.items():
            if name in limits and isinstance(value, (int, float)):
                low, high = limits[name]
                if value < low or value > high:
                    anomalies.append({"param": name, "value": value, "limit": [low, high]})
        status = "critical" if anomalies else "normal"
        risk = "high" if status == "critical" else "low"
        metrics = score(
            model_confidence=0.92 if anomalies else 0.88,
            data_completeness=1.0 if params else 0.0,
            risk_level=risk,
            evidence=["realtime_parameters", "spc_limits"],
            explanation="发现参数超限，建议设备工程师确认" if anomalies else "设备参数处于受控范围",
            agent=self.name,
            result={"status": status, "anomalies": anomalies, "suggestion": "人工确认维护" if anomalies else None},
        )
        return AgentOutput(**metrics)
