"""日志配置（Logging）。统一日志格式，方便排错。"""
import logging
from .settings import settings


def setup_logging() -> logging.Logger:
    """初始化根日志器（logger，记录程序运行信息的工具）并返回它。"""
    logger = logging.getLogger("scim")  # 项目代号 scim
    if not logger.handlers:
        handler = logging.StreamHandler()
        fmt = logging.Formatter(
            "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
        )
        handler.setFormatter(fmt)
        logger.addHandler(handler)
        logger.setLevel(settings.log_level)
        logger.propagate = False
    return logger


# 项目全局日志器
log = setup_logging()
