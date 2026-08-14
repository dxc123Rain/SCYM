"""四项决策指标的统一计算入口。"""
from typing import Any

from src.common.utils import clamp


def score(
    *,
    model_confidence: float,
    data_completeness: float,
    risk_level: str = "medium",
    approval_status: str = "not_required",
    requires_approval: bool = False,
    evidence: list[str] | None = None,
    explanation: str = "",
    agent: str,
    result: Any = None,
) -> dict[str, Any]:
    """返回统一 AgentOutput 所需字段。高风险或未批准动作不能自动执行。"""
    confidence = clamp(float(model_confidence))
    completeness = clamp(float(data_completeness))
    eligible = confidence >= 0.7 and completeness >= 0.8 and risk_level != "high"
    if requires_approval:
        eligible = eligible and approval_status == "approved"
    return {
        "result": result,
        "model_confidence": confidence,
        "data_completeness": completeness,
        "risk_level": risk_level,
        "auto_execution_eligible": eligible,
        "approval_status": approval_status,
        "evidence": evidence or [],
        "explanation": explanation,
        "agent": agent,
    }
