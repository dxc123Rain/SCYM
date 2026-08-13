"""通用工具（Utils）。"""
import time
import uuid


def gen_id(prefix: str = "id") -> str:
    """生成一个全局唯一 ID（UUID，不会重复的编号），用于批次号、会话号等。"""
    return f"{prefix}_{uuid.uuid4().hex[:12]}_{int(time.time())}"


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    """把数值限制在 [lo, hi] 区间（限幅）。"""
    return max(lo, min(hi, x))
