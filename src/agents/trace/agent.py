"""生产流转与追溯 Agent：执行冻结/解冻，不负责质量判定。"""
from src.agents.base_agent import AgentInput, AgentOutput, BaseAgent
from src.common.decision_scorer import score
from src.common.events import BusinessEvent, event_bus
from src.common.exceptions import ApprovalRequiredError


class TraceAgent(BaseAgent):
    name = "trace"
    intent = "trace"

    def __init__(self) -> None:
        super().__init__()
        self.handlers = {
            "quality_hold_requested": self._handle_hold,
            "quality_release_approved": self._handle_release,
        }

    def _handle_hold(self, event: BusinessEvent) -> AgentOutput:
        return self.hold(event.object_id, event.payload.get("reason", "quality_request"))

    def _handle_release(self, event: BusinessEvent) -> AgentOutput:
        return self.release(event.object_id, approval_status="approved")

    def run(self, input: AgentInput) -> AgentOutput:
        action = input.payload.get("action")
        if action == "hold":
            return self.hold(input.payload["object_id"], input.payload.get("reason", "quality_request"))
        if action == "release":
            return self.release(input.payload["object_id"], input.payload.get("approval_status", "pending"))
        return AgentOutput(**score(
            model_confidence=0.8, data_completeness=0.5, risk_level="medium",
            evidence=["trace_request"], explanation="请输入 hold 或 release 动作",
            agent=self.name, result={"status": "pending"},
        ))

    def hold(self, object_id: str, reason: str) -> AgentOutput:
        self.state_store.update(object_id, status="frozen", reason=reason)
        event_bus.publish(BusinessEvent(
            event_type="lot_hold_applied", producer=self.name,
            object_type="LOT", object_id=object_id,
            payload={"reason": reason, "status": "frozen"},
        ))
        return AgentOutput(**score(
            model_confidence=1.0, data_completeness=1.0, risk_level="medium",
            evidence=["quality_hold_requested"], explanation="已执行批次冻结",
            agent=self.name, result={"event_type": "lot_hold_applied", "object_id": object_id, "status": "frozen"},
        ))

    def release(self, object_id: str, approval_status: str) -> AgentOutput:
        if approval_status != "approved":
            raise ApprovalRequiredError("批次解冻必须收到 quality_release_approved")
        self.state_store.update(object_id, status="released", approval_status="approved")
        event_bus.publish(BusinessEvent(
            event_type="lot_released", producer=self.name,
            object_type="LOT", object_id=object_id,
            payload={"status": "released"},
        ))
        return AgentOutput(**score(
            model_confidence=1.0, data_completeness=1.0, risk_level="high",
            approval_status="approved", requires_approval=True,
            evidence=["quality_release_approved"], explanation="已按批准结果执行批次解冻",
            agent=self.name, result={"event_type": "lot_released", "object_id": object_id, "status": "released"},
        ))
