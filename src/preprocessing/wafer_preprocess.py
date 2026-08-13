"""晶圆图预处理（Preprocessing）。

把原始晶圆图（0/1 矩阵）整理成 AI 能吃的格式：
- 归一化（Normalize）：把数值缩放到固定范围
- 转 tensor（张量，PyTorch 里数据的基本容器，类似多维数组）

阶段 1 数据已经是 32x32 单通道，这里主要做"加通道维 + 转 tensor"。
"""
import numpy as np
import torch


def wafer_normalize(img: np.ndarray) -> np.ndarray:
    """
    归一化（Normalize）：保证数值范围合理。
    0/1 矩阵本身就在 [0,1]，这里做一次裁剪保险。
    """
    arr = np.asarray(img, dtype=np.float32)
    return np.clip(arr, 0.0, 1.0)


def wafer_to_tensor(img: np.ndarray) -> torch.Tensor:
    """
    把 2D 晶圆图转成模型输入 tensor（张量）。

    输出 shape: (1, 1, H, W)
      第1个1 = batch（一批）里只有 1 张
      第2个1 = 通道（channel）只有 1 个（灰度/黑白图）
    """
    arr = wafer_normalize(img)
    # 加通道维：(H, W) -> (1, H, W)
    arr = np.expand_dims(arr, axis=0)
    # 加 batch 维：(1, H, W) -> (1, 1, H, W)
    arr = np.expand_dims(arr, axis=0)
    return torch.from_numpy(arr).float()
