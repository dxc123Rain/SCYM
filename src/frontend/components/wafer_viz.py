"""晶圆图可视化（Visualization）。

把 0/1 晶圆图画成热力图（Heatmap，用颜色深浅表示好坏）：
  好芯片=浅色，坏芯片=深色（红色），一眼看出缺陷长啥样。
返回的 fig 可直接交给 Streamlit 显示。
"""
import numpy as np
import matplotlib

matplotlib.use("Agg")  # 用非交互后端，避免在没有显示器的环境报错
import matplotlib.pyplot as plt


def plot_wafer(img: np.ndarray) -> plt.Figure:
    """
    画一张晶圆图。img: 2D 数组（0=好, 1=坏）。
    返回 matplotlib 的 Figure 对象。
    """
    fig, ax = plt.subplots(figsize=(4, 4))
    # 用红白配色：坏(1)=红，好(0)=白
    ax.imshow(img, cmap="Reds", interpolation="nearest")
    ax.set_title("晶圆图（Wafer Map）")
    ax.set_xticks([])
    ax.set_yticks([])
    return fig
