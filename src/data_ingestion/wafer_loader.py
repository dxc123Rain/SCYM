"""晶圆图加载器（Wafer Loader）。

阶段 1 没有 GPU、也没有拿到真实 WM-811K 全量数据，所以先用**合成数据生成器**
造出和 WM-811K 同格式的 9 类缺陷晶圆图（32x32 的 0/1 矩阵，1=坏芯片）。
这样 CNN（卷积神经网络，认图的 AI）的架构、接口、训练流程与真实数据完全一致，
等以后拿到真实 WM-811K，只需改这个文件里的加载逻辑，上层不用动。

如果你有真实 WM-811K 的 .npz 文件，用 WaferWM811KLoader 加载（见文件末尾）。
"""
import numpy as np

from .schemas import DEFECT_CLASSES, WAFER_SIZE, WaferRecord


def _circle_mask(size: int = WAFER_SIZE) -> np.ndarray:
    """生成圆形晶圆掩码（mask，哪些格子属于晶圆本体）。"""
    y, x = np.ogrid[:size, :size]
    center = (size - 1) / 2.0
    r = size / 2.0 - 1
    return (x - center) ** 2 + (y - center) ** 2 <= r ** 2


def _disc(cx: float, cy: float, radius: float, size: int = WAFER_SIZE):
    """生成一个实心圆盘（圆形区域）的行列索引。"""
    y, x = np.ogrid[:size, :size]
    m = (x - cx) ** 2 + (y - cy) ** 2 <= radius ** 2
    return m


def _ring(inner: float, outer: float, size: int = WAFER_SIZE) -> np.ndarray:
    """生成一个圆环（甜甜圈形状）区域的掩码。inner/outer 是半径占半宽的比例。"""
    y, x = np.ogrid[:size, :size]
    center = (size - 1) / 2.0
    half = size / 2.0
    d2 = (x - center) ** 2 + (y - center) ** 2
    r_in, r_out = (inner * half) ** 2, (outer * half) ** 2
    return (d2 >= r_in) & (d2 <= r_out)


def generate_synthetic_wafer(pattern: str, size: int = WAFER_SIZE, seed: int = None) -> np.ndarray:
    """
    生成一张合成晶圆图（32x32 的 0/1 矩阵，1=坏芯片 0=好芯片）。

    pattern: DEFECT_CLASSES 里的某一种。
    返回 numpy 数组，shape=(size, size)，dtype=float32。
    """
    if seed is not None:
        np.random.seed(seed)

    img = np.zeros((size, size), dtype=np.float32)
    mask = _circle_mask(size)

    # 基线：约 2% 的随机坏芯片（正常晶圆也有零星不良）
    img[mask] = (np.random.rand(int(mask.sum())) < 0.02).astype(np.float32)

    cy = cx = (size - 1) / 2.0

    if pattern == "Center":
        img[_disc(cx, cy, size * 0.18)] = 1.0
    elif pattern == "Edge-Ring":
        img[_ring(0.78, 0.95, size)] = 1.0
    elif pattern == "Ring":
        img[_ring(0.45, 0.60, size)] = 1.0
    elif pattern == "Near-full":
        img[_ring(0.70, 0.92, size)] = 1.0
    elif pattern == "Edge-Loc":
        ang = np.random.rand() * 2 * np.pi
        ex = cx + 0.8 * (size / 2) * np.cos(ang)
        ey = cy + 0.8 * (size / 2) * np.sin(ang)
        img[_disc(ex, ey, size * 0.12)] = 1.0
    elif pattern == "Loc":
        ex = np.random.randint(int(size * 0.30), int(size * 0.70))
        ey = np.random.randint(int(size * 0.30), int(size * 0.70))
        img[_disc(ex, ey, size * 0.12)] = 1.0
    elif pattern == "Scratch":
        x0, y0 = np.random.randint(0, size, 2)
        ang = np.random.rand() * np.pi
        for t in np.linspace(0, size * 0.8, size):
            xx = int(x0 + t * np.cos(ang))
            yy = int(y0 + t * np.sin(ang))
            if 0 <= xx < size and 0 <= yy < size:
                img[yy, xx] = 1.0
    elif pattern == "Random":
        img[mask] = (np.random.rand(int(mask.sum())) < 0.25).astype(np.float32)
    elif pattern == "None":
        pass  # 只保留基线零星不良
    else:
        raise ValueError(f"未知缺陷类型: {pattern}")

    img[~mask] = 0.0  # 圆外的不算
    return img


def generate_dataset(n_per_class: int = 300, seed: int = 42):
    """
    生成训练/演示用的合成数据集。

    返回 (images, labels)：
      images: shape=(N, size, size) 的 float32 数组
      labels: shape=(N,) 的整数，对应 DEFECT_CLASSES 的下标
    """
    rng = np.random.RandomState(seed)
    images, labels = [], []
    for idx, pat in enumerate(DEFECT_CLASSES):
        for i in range(n_per_class):
            img = generate_synthetic_wafer(pat, seed=int(rng.randint(0, 1_000_000)))
            images.append(img)
            labels.append(idx)
    images = np.stack(images, axis=0)
    labels = np.array(labels, dtype=np.int64)
    return images, labels


class WaferWM811KLoader:
    """
    真实 WM-811K 数据集加载器（占位）。

    WM-811K 是台积电发布的公开晶圆图数据集（81 万张，标注 9 类缺陷）。
    你拿到 .npz 后，把下面方法实现即可，上层（模型/接口）不用改。
    """

    def __init__(self, npz_path: str):
        self.npz_path = npz_path

    def load(self):
        raise NotImplementedError(
            "WM-811K 真实加载尚未实现：请把数据集 .npz 放到本地，"
            "在这里读取数组并按 DEFECT_CLASSES 顺序返回 (images, labels)。"
        )
