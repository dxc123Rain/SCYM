"""工艺改善与受控变更 Agent（只提交命令，不直接写设备）。"""
from src.agents.base_agent import AgentInput, AgentOutput, BaseAgent
from src.common.decision_scorer import score
from src.common.events import BusinessEvent
from src.common.exceptions import ApprovalRequiredError, ChangeRejectedError
from src.common.utils import gen_id


class ImproveAgent(BaseAgent):
    name = "improve"
    intent = "improve"

    def __init__(self) -> None:
        super().__init__()
        self.handlers = {
            "yield_anomaly_confirmed": self._handle_candidate,
            "approval_granted": self._handle_approval,
            "approval_rejected": self._handle_rejection,
            "effect_evaluated": self._handle_effect,
            "effect_evaluation_approved": self._handle_effect_approval,
        }

    def _handle_candidate(self, event: BusinessEvent) -> AgentOutput:
        return self.run(AgentInput(payload={**event.payload, "change_id": event.object_id}))

    def _handle_approval(self, event: BusinessEvent) -> AgentOutput:
        state = self.state_store.update(event.object_id, state="APPROVED", approval_status="approved")
        return self._state_output(event.object_id, state, "变更已获批准，等待设备执行服务")

    def _handle_rejection(self, event: BusinessEvent) -> AgentOutput:
        state = self.state_store.update(event.object_id, state="REJECTED", approval_status="rejected")
        return self._state_output(event.object_id, state, "变更提案被驳回，尚未执行任何设备写参")

    def _handle_effect(self, event: BusinessEvent) -> AgentOutput:
        result = event.payload.get("result")
        state = "VALIDATING" if result is None else ("RELEASED" if result == "passed" else "ROLLBACK_REQUESTED")
        saved = self.state_store.update(event.object_id, state=state, effect_result=result)
        return self._state_output(event.object_id, saved, "效果评估已记录，需审批后才能发布或回退")

    def _handle_effect_approval(self, event: BusinessEvent) -> AgentOutput:
        result = event.payload.get("result", "passed")
        state = "RELEASE_PENDING" if result == "passed" else "ROLLBACK_REQUESTED"
        saved = self.state_store.update(
            event.object_id,
            state=state,
            approval_status="approved",
            effect_evaluation_approved=True,
        )
        return self._state_output(event.object_id, saved, "效果评估已获工艺工程师批准，等待设备执行服务完成")

    def _state_output(self, object_id: str, state: dict, explanation: str) -> AgentOutput:
        return AgentOutput(**score(
            model_confidence=1.0,
            data_completeness=1.0,
            risk_level="high" if state.get("state") in {"APPROVED", "ROLLBACK_REQUESTED"} else "medium",
            approval_status=state.get("approval_status", "pending"),
            requires_approval=True,
            evidence=[f"state_store:{object_id}"],
            explanation=explanation,
            agent=self.name,
            result=state,
        ))

    def run(self, input: AgentInput) -> AgentOutput:
        payload = input.payload
        change_id = payload.get("change_id") or gen_id("chg")
        state = self.state_store.put(change_id, {
            "change_id": change_id,
            "state": "PROPOSED",
            "approval_status": "pending",
            "proposal": payload.get("optimization", payload),
            "rollback_recipe_version": payload.get("recipe_version", "previous_approved"),
        })
        return self._state_output(change_id, state, "已生成改善提案，等待人工审批；Agent 不直接写设备")

    def execute_command(self, change_id: str, approval_status: str) -> AgentOutput:
        if approval_status != "approved":
            raise ApprovalRequiredError("必须先由审批工作流服务发布 approval_granted")
        state = self.state_store.update(change_id, state="SMALL_BATCH_RUNNING")
        return self._state_output(change_id, state, "已提交小批执行命令，由独立设备执行服务写参")
