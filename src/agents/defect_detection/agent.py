"""缺陷识别 Agent（Defect Detection Agent）。

职责：给一张晶圆图，调用 CNN 模型识别缺陷模式，再附上"人话解释"和置信度。
对外接口统一：run(wafer_img) -> dict。
"""
import numpy as np

from src.agents.base_agent import BaseAgent
from src.models.defect_cnn.infer import predict
from src.agents.defect_detection.prompts import explain
from src.config import log


class DefectDetectionAgent(BaseAgent):
    name = "defect_detection"

    def run(self, wafer_img: np.ndarray) -> dict:
        """
        参数 wafer_img: 2D numpy 数组（0/1 矩阵）
        返回: 统一结论字典
        """
        if wafer_img is None:
            raise ValueError("晶圆图不能为空")

        log.info("缺陷识别 Agent 开始工作...")
        res = predict(wafer_img)
        pattern = res["pattern"]

        return {
            "agent": self.name,
            "pattern": pattern,
            "confidence": res["confidence"],
            "probs": res["probs"],
            "explanation": explain(pattern),
        }
