from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class Tool(ABC):
    """
    Tool 抽象基类。

    这个类用于统一“可被模型调用的工具”的对外契约，确保每个工具都能提供：
    1) 稳定的标识（name），用于被路由/选择与在日志中定位；
    2) 清晰的能力描述（description），用于让模型理解该工具做什么；
    3) 结构化入参规范（parameters），用于与 OpenAI tools/function calling 协议对齐；
    4) 统一的执行入口（execute），用于承载具体业务逻辑并返回可直接给模型的文本结果。

    约定：
    - parameters 必须是符合 JSON Schema 的 dict（通常包含 type/properties/required 等字段）。
    - execute 返回值为 str，建议为对用户/模型友好的可读文本（必要时可返回 JSON 字符串）。
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """工具的唯一名称（建议使用稳定的英文/下划线命名）。"""

    @property
    @abstractmethod
    def description(self) -> str:
        """工具功能的简要说明，用于帮助模型理解何时使用该工具。"""

    @property
    @abstractmethod
    def parameters(self) -> dict:
        """工具的参数定义（JSON Schema dict），用于 function calling 入参校验/生成。"""

    @abstractmethod
    async def execute(self, **kwargs: Any) -> str:
        """执行工具逻辑，kwargs 为模型传入的参数，返回文本结果。"""

    def to_function_definition(self) -> dict:
        """
        生成 OpenAI tools 所需的 function 定义结构。

        返回格式示例：
        {
          "type": "function",
          "function": {
            "name": "...",
            "description": "...",
            "parameters": {...}
          }
        }
        """

        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

