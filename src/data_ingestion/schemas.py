"""数据模型定义（Schemas）。

只放纯数据结构/常量，不依赖外部库，方便别处直接引用。
"""
from dataclasses import dataclass
from typing import List, Optional

# 晶圆图尺寸：32x32 的网格（网格上每个小格=一颗小芯片 die）
WAFER_SIZE = 32

# WM-811K 标准的 9 类缺陷模式（Defect Pattern）
# 顺序固定，模型输出层的 9 个神经元与此一一对应
DEFECT_CLASSES: List[str] = [
    "None",        # 无缺陷（好片）
    "Center",      # 中心斑（晶圆正中间坏了一片）
    "Edge-Ring",   # 边缘环（靠外圈一圈坏，像甜甜圈边）
    "Edge-Loc",    # 边缘局域（外圈某处一小撮坏）
    "Loc",         # 局域（中间某处一小撮坏）
    "Random",      # 随机（满天星似的散点坏）
    "Ring",        # 环（中间一圈坏）
    "Near-full",   # 近满（几乎整片坏，只留中心一点好）
    "Scratch",     # 划痕（一道线状的坏）
]


@dataclass
class WaferRecord:
    """一条晶圆记录。"""
    wafer_id: str
    pattern: str               # 真实标签（训练用）
    image: List[List[float]]   # 二维数组，0=好 1=坏
    source: str = "synthetic"  # 数据来源
