"""缺陷 CNN 推理（Inference，用训练好的模型做预测）。

载入权重 → 输入一张晶圆图 → 输出缺陷类型 + 置信度（Confidence，有多确定）。
"""
import torch
import numpy as np
from pathlib import Path

from src.models.defect_cnn.model import DefectCNN
from src.data_ingestion.wafer_loader import DEFECT_CLASSES
from src.preprocessing.wafer_preprocess import wafer_to_tensor
from src.config import log

_WEIGHTS = Path(__file__).parent / "model_weights.pt"


def predict(img: np.ndarray) -> dict:
    """
    对一张晶圆图做缺陷识别。

    参数 img: 2D numpy 数组（0/1 矩阵，1=坏芯片）
    返回: {"pattern": 缺陷类型, "confidence": 0~1, "probs": {各类概率}}
    """
    if not _WEIGHTS.exists():
        raise FileNotFoundError(
            f"未找到模型权重 {_WEIGHTS}，请先运行：python -m src.models.defect_cnn.train"
        )

    model = DefectCNN(n_classes=len(DEFECT_CLASSES))
    model.load_state_dict(torch.load(_WEIGHTS, map_location="cpu"))
    model.eval()

    x = wafer_to_tensor(img)
    with torch.no_grad():              # 推理时不算梯度，省内存省时间
        logits = model(x)
        probs = torch.softmax(logits, dim=1)[0].numpy()

    idx = int(probs.argmax())
    log.info(f"识别结果: {DEFECT_CLASSES[idx]} (置信度 {probs[idx]:.3f})")
    return {
        "pattern": DEFECT_CLASSES[idx],
        "confidence": float(probs[idx]),
        "probs": {c: float(p) for c, p in zip(DEFECT_CLASSES, probs)},
    }
