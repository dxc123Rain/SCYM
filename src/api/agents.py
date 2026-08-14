"""五大业务 Agent 的 REST 接口。"""
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from src.agents.base_agent import AgentInput
from src.orchestrator.router import AGENTS
from src.common.events import BusinessEvent, event_bus
from src.common.response import fail, success
from src.orchestrator.approval import approval_service


router = APIRouter(tags=["agents"])
monitor_agent = AGENTS["anomaly"]
yield_agent = AGENTS["yield"]
improve_agent = AGENTS["improve"]
trace_agent = AGENTS["trace"]


class PayloadRequest(BaseModel):
    payload: dict[str, Any] = Field(default_factory=dict)


class ApprovalRequest(BaseModel):
    approval_target: str
    object_id: str
    object_type: str = "LOT"
    decision: str
    approver: str
    payload: dict[str, Any] = Field(default_factory=dict)


class TraceRequest(BaseModel):
    object_id: str
    object_type: str = "LOT"
    reason: str = "quality_request"
    approval_status: str = "pending"


def _data(output: Any) -> dict[str, Any]:
    if hasattr(output, "model_dump"):
        return output.model_dump()
    return output


@router.post("/yield/predict")
def predict_yield(req: PayloadRequest):
    output = yield_agent.run(AgentInput(payload=req.payload))
    return success(_data(output), decision_metrics=output.model_dump(include={
        "model_confidence", "data_completeness", "risk_level", "auto_execution_eligible"
    }))


@router.post("/monitor/status")
def monitor_status(req: PayloadRequest):
    output = monitor_agent.run(AgentInput(payload=req.payload))
    return success(_data(output), decision_metrics=output.model_dump(include={
        "model_confidence", "data_completeness", "risk_level", "auto_execution_eligible"
    }))


@router.post("/improve/propose")
def improve_propose(req: PayloadRequest):
    output = improve_agent.run(AgentInput(payload=req.payload))
    return success(_data(output), decision_metrics=output.model_dump(include={
        "model_confidence", "data_completeness", "risk_level", "auto_execution_eligible"
    }))


@router.post("/improve/approve")
def improve_approve(req: ApprovalRequest):
    try:
        record = approval_service.decide(
            approval_target=req.approval_target,
            object_id=req.object_id,
            object_type=req.object_type,
            decision=req.decision,
            approver=req.approver,
            payload=req.payload,
        )
        return success(record)
    except ValueError as exc:
        return fail(str(exc), code=40001)


@router.post("/improve/execute")
def improve_execute(req: PayloadRequest):
    try:
        status = req.payload.get("approval_status", "pending")
        output = improve_agent.execute_command(req.payload["change_id"], status)
        return success(_data(output), decision_metrics=output.model_dump(include={
            "model_confidence", "data_completeness", "risk_level", "auto_execution_eligible"
        }))
    except Exception as exc:
        return fail(str(exc), code=40006)


@router.post("/trace/hold")
def trace_hold(req: TraceRequest):
    output = trace_agent.hold(req.object_id, req.reason)
    return success(_data(output), decision_metrics=output.model_dump(include={
        "model_confidence", "data_completeness", "risk_level", "auto_execution_eligible"
    }))


@router.post("/trace/release")
def trace_release(req: TraceRequest):
    try:
        output = trace_agent.release(req.object_id, req.approval_status)
        return success(_data(output), decision_metrics=output.model_dump(include={
            "model_confidence", "data_completeness", "risk_level", "auto_execution_eligible"
        }))
    except Exception as exc:
        return fail(str(exc), code=40006)


@router.post("/events")
def publish_event(event: BusinessEvent):
    """本地联调入口；生产环境应由受控事件接入服务调用。"""
    results = event_bus.publish(event)
    return success({"event_id": event.event_id, "handled": len(results)})


@router.post("/approvals")
def approve(req: ApprovalRequest):
    return improve_approve(req)
