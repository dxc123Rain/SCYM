"""Agent 基类（Base Agent）。

五大智能体（Agent，智能助手程序）都继承它，统一接口：
    run(input) -> dict  返回 {结果, 置信度, 解释}
这样 orchestrator（编排器，负责把任务分给对的 Agent）调度时不用管具体是哪个 Agent。
"""
from abc import ABC, abstractmethod
from typing import Any


class BaseAgent(ABC):
    name: str = "base"

    @abstractmethod
    def run(self, input: Any) -> dict:
        """执行任务，返回带置信度的结论字典。"""
        raise NotImplementedError
