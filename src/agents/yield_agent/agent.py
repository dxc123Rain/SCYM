"""良率分析与根因定位 Agent。"""
from src.agents.base_agent import AgentInput, AgentOutput, BaseAgent
from src.common.decision_scorer import score
from src.common.events import BusinessEvent, event_bus


class YieldAgent(BaseAgent):
    name = "yield"
    intent = "yield"

    def __init__(self) -> None:
        super().__init__()
        self.handlers = {"inspection_done": self._handle_inspection}

    def _handle_inspection(self, event: BusinessEvent) -> AgentOutput:
        output = self.run(AgentInput(payload=event.payload, user_id=event.actor_id))
        if output.result.get("event_type"):
            event_bus.publish(BusinessEvent(
                event_type=output.result["event_type"],
                producer=self.name,
                causation_id=event.event_id,
                actor_id=event.actor_id,
                object_type=event.object_type,
                object_id=event.object_id,
                trace_id=event.trace_id,
                payload=output.result,
            ))
        return output

    def run(self, input: AgentInput) -> AgentOutput:
        payload = input.payload
        measured = payload.get("measured_yield", payload.get("yield", 0.0))
        measured = float(measured)
        factors = payload.get("factors", ["process_step", "equipment_id", "material_lot"])
        contributions = payload.get("contributions", {})
        if not contributions:
            share = round(1.0 / len(factors), 3) if factors else 0.0
            contributions = {factor: share for factor in factors}
        candidates = [
            {
                "factor": factor,
                "contribution": value,
                "causality_evidence_level": "CORRELATION_ONLY",
            }
            for factor, value in sorted(contributions.items(), key=lambda item: item[1], reverse=True)
        ]
        metrics = score(
            model_confidence=0.72 if candidates else 0.3,
            data_completeness=0.9 if payload else 0.0,
            risk_level="medium" if measured < 0.95 else "low",
            approval_status="pending" if measured < 0.95 else "not_required",
            requires_approval=measured < 0.95,
            evidence=["yield_history", "process_parameters", "candidate_contributions"],
            explanation="输出候选根因假设；统计相关不等于已确认因果",
            agent=self.name,
            result={
                "measured_yield": measured,
                "candidate_root_causes": candidates,
                "event_type": "yield_anomaly_candidate" if measured < 0.95 else None,
                "optimization": payload.get("optimization"),
            },
        )
        return AgentOutput(**metrics)
