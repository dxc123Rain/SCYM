"""审批工作流服务。

审批服务只接收授权界面的人工动作并发布事件；问答入口不能代为审批。
"""
from typing import Any

from src.common.events import BusinessEvent, event_bus
from src.common.utils import gen_id


class ApprovalWorkflowService:
    def __init__(self) -> None:
        self.records: dict[str, dict[str, Any]] = {}

    def decide(
        self,
        *,
        approval_target: str,
        object_id: str,
        decision: str,
        approver: str,
        object_type: str = "LOT",
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if decision not in {"approve", "reject"}:
            raise ValueError("decision 必须是 approve 或 reject")
        approval_id = gen_id("apr")
        status = "approved" if decision == "approve" else "rejected"
        record = {
            "approval_id": approval_id,
            "approval_target": approval_target,
            "object_id": object_id,
            "approver": approver,
            "status": status,
            "payload": payload or {},
        }
        self.records[approval_id] = record
        if decision == "reject":
            event_types = ["approval_rejected"]
        else:
            target_events = {
                "quality_release": "quality_release_approved",
                "yield_anomaly": "yield_anomaly_confirmed",
                "effect_evaluation": "effect_evaluation_approved",
            }
            event_types = [target_events.get(approval_target, "approval_granted")]
        for event_type in event_types:
            event_bus.publish(BusinessEvent(
                event_type=event_type,
                producer="approval-workflow-service",
                actor_id=approver,
                object_type=object_type,
                object_id=object_id,
                payload={"approval_id": approval_id, "approval_target": approval_target, **(payload or {})},
            ))
        return record


approval_service = ApprovalWorkflowService()
