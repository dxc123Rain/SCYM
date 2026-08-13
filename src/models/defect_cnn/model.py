"""缺陷识别 CNN（卷积神经网络，Convolutional Neural Network）。

CNN 特别擅长"看图认图案"——正好用来认晶圆图上的缺陷模式。
结构：3 层"卷积+激活+池化"（提取图案特征），再接 2 层全连接（分类）。
输入：(1, 1, 32, 32) 的单通道晶圆图；输出：9 类缺陷的概率分布。
"""
import torch
import torch.nn as nn


class DefectCNN(nn.Module):
    def __init__(self, n_classes: int = 9):
        super().__init__()
        # 特征提取器（features）：卷积越多，能抓的图案越复杂
        self.features = nn.Sequential(
            # 第1层：16 个 3x3 卷积核，池化后 32x32 -> 16x16
            nn.Conv2d(1, 16, kernel_size=3, padding=1),
            nn.ReLU(),                       # 激活函数，加非线性
            nn.MaxPool2d(2),
            # 第2层：32 个核，16x16 -> 8x8
            nn.Conv2d(16, 32, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2),
            # 第3层：64 个核，8x8 -> 4x4
            nn.Conv2d(32, 64, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2),
        )
        # 分类器（classifier）：把特征压成 9 类分数
        self.classifier = nn.Sequential(
            nn.Flatten(),                    # 展平成一维
            nn.Linear(64 * 4 * 4, 128),
            nn.ReLU(),
            nn.Dropout(0.3),               # 随机丢弃部分连接，防过拟合（overfitting，死记训练集）
            nn.Linear(128, n_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.classifier(self.features(x))
