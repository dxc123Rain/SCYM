"""统一返回体（Unified Response）。

所有接口（endpoint，对外开的门牌号）都返回同一个结构，前端/调用方好处理：
{ "code": 0, "msg": "ok", "data": ..., "confidence": 0.92 }
"""
from typing import Any, Optional
from pydantic import BaseModel


class ApiResponse(BaseModel):
    code: int = 0                 # 0=成功，非0=出错
    msg: str = "ok"              # 提示信息
    data: Any = None             # 业务数据
    confidence: Optional[float] = None  # 置信度（Confidence，AI 对自己答案有多确定，0~1）


def success(data: Any = None, confidence: Optional[float] = None, msg: str = "ok") -> ApiResponse:
    """构造成功返回。"""
    return ApiResponse(code=0, msg=msg, data=data, confidence=confidence)


def fail(msg: str, code: int = 1, data: Any = None) -> ApiResponse:
    """构造失败返回。"""
    return ApiResponse(code=code, msg=msg, data=data)
