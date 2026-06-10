from __future__ import annotations

from agent.tools.base import Tool


class ToolRegistry:
    """
    ToolRegistry 用于管理一组 Tool，并提供“注册/枚举/执行”的统一入口。

    典型用法是：
    - 先将各个 Tool 实例注册进来；
    - 通过 get_definitions() 生成 OpenAI tools 所需的 JSON 定义列表；
    - 在收到模型回调的 tool name + arguments 后，通过 execute() 定位并执行对应工具。
    """

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        """
        注册一个工具。

        - 以 tool.name 作为 key 存储
        - 若同名工具重复注册，将覆盖旧实例（保持行为简单、可预测）
        """

        self._tools[tool.name] = tool

    def get_definitions(self) -> list[dict]:
        """遍历所有工具，生成 OpenAI tools/function calling 的 JSON 定义列表。"""

        return [tool.to_function_definition() for tool in self._tools.values()]

    async def execute(self, name: str, arguments: dict) -> str:
        """
        根据工具名执行指定工具。

        - 工具不存在：返回错误信息
        - 执行异常：捕获异常并返回错误信息
        """

        tool = self._tools.get(name)
        if tool is None:
            available = ", ".join(self.list_tools())
            return f"未找到工具：{name}。已注册工具：{available}" if available else f"未找到工具：{name}。当前未注册任何工具。"

        try:
            arguments = arguments or {}
            if not isinstance(arguments, dict):
                return f"工具参数必须是 dict，实际类型：{type(arguments).__name__}"
            return await tool.execute(**arguments)
        except Exception as exc:
            return f"工具执行失败：{name}，错误：{exc}"

    def list_tools(self) -> list[str]:
        """返回所有已注册的工具名称（按注册表当前顺序）。"""

        return list(self._tools.keys())
