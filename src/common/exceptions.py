"""自定义异常（Custom Exceptions）。

统一异常类型，方便在 API 层统一捕获并返回友好错误。
"""


class SCYMError(Exception):
    """项目基础异常。"""


class NotFoundError(SCYMError):
    """资源找不到（如批次/模型不存在）。"""


class ModelNotTrainedError(SCYMError):
    """模型权重（weights，训练出来的参数文件）还没训练/加载。"""


class InvalidInputError(SCYMError):
    """输入字段不完整或格式不正确。"""


class ApprovalRequiredError(SCYMError):
    """动作需要人工审批，但当前尚未批准。"""


class ChangeRejectedError(SCYMError):
    """尚未执行的变更提案被驳回。"""


class EquipmentInterfaceUnavailable(SCYMError):
    """设备自动化接口不可用，系统必须保持现状。"""
