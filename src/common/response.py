"""统一返回体（Unified Response）。

所有接口（endpoint，对外开的门牌号）都返回同一个结构，前端/调用方好处理：
{ "code": 0, "msg": "ok", "data": ..., "decision_metrics": {...} }
"""
from typing import Any, Optional
from pydantic import BaseModel


class ApiResponse(BaseModel):
    code: int = 0                 # 0=成功，非0=出错
    msg: str = "ok"              # 提示信息
    data: Any = None             # 业务数据
    decision_metrics: Optional[dict[str, Any]] = None  # 四项决策指标
    confidence: Optional[float] = None  # 兼容旧客户端的模型置信度


def success(
    data: Any = None,
    confidence: Optional[float] = None,
    decision_metrics: Optional[dict[str, Any]] = None,
    msg: str = "ok",
) -> ApiResponse:
    """构造成功返回。"""
    if decision_metrics is None and isinstance(data, dict):
        keys = {"model_confidence", "data_completeness", "risk_level", "auto_execution_eligible"}
        if keys.issubset(data):
            decision_metrics = {key: data[key] for key in keys}
    return ApiResponse(
        code=0,
        msg=msg,
        data=data,
        decision_metrics=decision_metrics,
        confidence=confidence,
    )


def fail(msg: str, code: int = 1, data: Any = None) -> ApiResponse:
    """构造失败返回。"""
    return ApiResponse(code=code, msg=msg, data=data)
