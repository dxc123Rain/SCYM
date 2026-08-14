"""缺陷识别 Agent（Defect Detection Agent）。

职责：给一张晶圆图，调用 CNN 模型识别缺陷模式，再附上"人话解释"和置信度。
对外接口统一：run(wafer_img) -> dict。
"""
import numpy as np

from src.agents.base_agent import AgentInput, AgentOutput, BaseAgent
from src.common.decision_scorer import score
from src.common.events import BusinessEvent, event_bus
from src.agents.defect_detection.prompts import explain
from src.config import log


class DefectDetectionAgent(BaseAgent):
    name = "diagnosis"
    intent = "defect"

    def __init__(self) -> None:
        super().__init__()
        self.handlers = {"inspection_requested": self._handle_inspection}

    def _handle_inspection(self, event: BusinessEvent) -> AgentOutput:
        output = self.run(AgentInput(payload=event.payload, user_id=event.actor_id))
        result = output.result if isinstance(output.result, dict) else {}
        event_type = result.get("event_type")
        if event_type:
            event_bus.publish(BusinessEvent(
                event_type=event_type,
                producer=self.name,
                causation_id=event.event_id,
                actor_id=event.actor_id,
                object_type=event.object_type,
                object_id=event.object_id,
                trace_id=event.trace_id,
                payload={"reason": "qualification_failed", **result},
            ))
        return output

    def run(self, input: AgentInput | np.ndarray) -> AgentOutput:
        """
        参数 wafer_img: 2D numpy 数组（0/1 矩阵）
        返回: 统一结论字典
        """
        wafer_img = input.payload.get("wafer") if isinstance(input, AgentInput) else input
        if wafer_img is None:
            raise ValueError("晶圆图不能为空")

        log.info("缺陷识别 Agent 开始工作...")
        # 延迟加载 PyTorch 模型，让健康检查、事件契约和其他 Agent 在未安装
        # 深度学习依赖时仍能启动；真正调用识别时再提示模型依赖/权重问题。
        from src.models.defect_cnn.infer import predict

        res = predict(wafer_img)
        pattern = res["pattern"]

        # 阶段 1 先完成识别；质量合格判定需要量测/测试数据，缺失时转人工复检。
        has_quality_data = isinstance(input, AgentInput) and bool(
            input.payload.get("measurement") or input.payload.get("test_result")
        )
        qualification = input.payload.get("qualification") if isinstance(input, AgentInput) else None
        if qualification is None:
            qualification = "pending_manual_review" if not has_quality_data else "pass"
        risk = "high" if qualification == "fail" else "medium"
        metrics = score(
            model_confidence=res["confidence"],
            data_completeness=1.0 if has_quality_data else 0.55,
            risk_level=risk,
            evidence=["defect_cnn.probs", "wafer_image"],
            explanation=explain(pattern),
            agent=self.name,
            result={
                "pattern": pattern,
                "probabilities": res["probs"],
                "probs": res["probs"],
                "confidence": res["confidence"],
                "qualification": qualification,
                "event_type": "quality_hold_requested" if qualification == "fail" else None,
            },
        )
        return AgentOutput(**metrics)
