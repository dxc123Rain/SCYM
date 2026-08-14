"""缺陷识别接口（Endpoint，对外开的门牌号）。

提供：
  POST /defect/predict
    请求体（二选一）：
      {"pattern": "Center"}            -> 生成一张该类型的合成晶圆图并识别（演示用）
      {"wafer": [[0,1,...], ...]}     -> 对传入的真实晶圆图（0/1 二维数组）识别
    返回统一结构：{code, msg, data, confidence}
"""
from typing import List, Optional
import numpy as np
from fastapi import APIRouter
from pydantic import BaseModel

from src.common.response import success, fail
from src.agents.defect_detection.agent import DefectDetectionAgent
from src.data_ingestion.wafer_loader import generate_synthetic_wafer, DEFECT_CLASSES

router = APIRouter(prefix="/defect", tags=["defect"])
_agent = DefectDetectionAgent()


class DefectPredictReq(BaseModel):
    pattern: Optional[str] = None                 # 传这个=生成演示图
    wafer: Optional[List[List[float]]] = None     # 传这个=用真实图


@router.post("/predict")
def predict(req: DefectPredictReq):
    try:
        if req.wafer is not None:
            img = np.array(req.wafer, dtype=np.float32)
            if img.ndim != 2:
                return fail("wafer 必须是二维数组")
        elif req.pattern is not None:
            if req.pattern not in DEFECT_CLASSES:
                return fail(f"pattern 必须是以下之一：{DEFECT_CLASSES}")
            img = generate_synthetic_wafer(req.pattern)
        else:
            return fail("请传入 pattern（生成演示图）或 wafer（真实晶圆图）")

        result = _agent.run(img)
        data = result.model_dump()
        data.update(result.result if isinstance(result.result, dict) else {})
        return success(
            data,
            confidence=result.model_confidence,
            decision_metrics={
                "model_confidence": result.model_confidence,
                "data_completeness": result.data_completeness,
                "risk_level": result.risk_level,
                "auto_execution_eligible": result.auto_execution_eligible,
            },
        )
    except Exception as e:  # 兜底，别让服务挂掉
        return fail(f"识别失败：{e}")


@router.post("/diagnose")
def diagnose(req: DefectPredictReq):
    """新版命名；与 /defect/predict 保持相同输入兼容。"""
    return predict(req)
