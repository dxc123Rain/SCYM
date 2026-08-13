"""缺陷 CNN 训练脚本（Training Script）。

用合成晶圆图数据集训练 DefectCNN，把权重（weights，训练出来的参数）存到
同目录的 model_weights.pt。

因为没有 GPU，模型小、数据量适中（默认每类 300 张 = 2700 张），
CPU（中央处理器，电脑主芯片）上几秒就能跑完。
"""
import torch
import torch.nn as nn
from torch.utils.data import TensorDataset, DataLoader
from pathlib import Path

from src.data_ingestion.wafer_loader import generate_dataset
from src.models.defect_cnn.model import DefectCNN
from src.config import log


def train(
    epochs: int = 8,
    batch_size: int = 32,
    lr: float = 1e-3,
    n_per_class: int = 300,
    device: str = "cpu",
) -> Path:
    """
    训练并返回权重文件路径。
    想调参就改这里：epochs=训练轮数，n_per_class=每类造多少张。
    """
    log.info("生成合成数据集...")
    imgs, labels = generate_dataset(n_per_class=n_per_class)
    imgs_t = torch.from_numpy(imgs).unsqueeze(1).float()  # (N,1,32,32)
    ds = TensorDataset(imgs_t, torch.from_numpy(labels))
    dl = DataLoader(ds, batch_size=batch_size, shuffle=True)

    model = DefectCNN(n_classes=9).to(device)
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)

    log.info("开始训练...")
    model.train()
    for ep in range(epochs):
        total_loss = 0.0
        for xb, yb in dl:
            xb, yb = xb.to(device), yb.to(device)
            optimizer.zero_grad()
            out = model(xb)
            loss = criterion(out, yb)
            loss.backward()          # 反向传播（backpropagation，算每个参数该怎么调）
            optimizer.step()          # 更新参数
            total_loss += loss.item() * len(xb)
        avg = total_loss / len(ds)
        log.info(f"epoch {ep + 1}/{epochs}  loss={avg:.4f}")

    out_path = Path(__file__).parent / "model_weights.pt"
    torch.save(model.state_dict(), out_path)
    log.info(f"权重已保存 -> {out_path}")
    return out_path


if __name__ == "__main__":
    train()
