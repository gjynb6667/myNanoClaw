from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from agent.loop import AgentLoop
from agent.tools.base import Tool
from agent.tools.registry import ToolRegistry
from providers.base import LLMProvider


@dataclass(slots=True)
class _DummySessionManager:
    def get_history(self, session_key: str) -> list[dict]:
        return []

    def save_message(self, session_key: str, message: dict) -> None:
        return None

    def clear(self, session_key: str) -> None:
        return None


class _SubagentContext:
    def __init__(self, system_prompt: str) -> None:
        self._system_prompt = system_prompt

    def build_messages(self, history: Any = None, current_message: str = "") -> list[dict]:
        messages: list[dict[str, Any]] = [{"role": "system", "content": self._system_prompt}]
        if history:
            messages.extend(list(history))
        if current_message != "":
            messages.append({"role": "user", "content": current_message})
        return messages


class SpawnSubagentTool(Tool):
    def __init__(
        self,
        provider_factory: Callable[[str | None], LLMProvider],
        tools_registry: ToolRegistry,
        workspace: str,
        current_depth: int = 0,
        max_depth: int = 2,
    ) -> None:
        self.provider_factory = provider_factory
        self.tools_registry = tools_registry
        self.workspace = workspace
        self.current_depth = current_depth
        self.max_depth = max_depth

    @property
    def name(self) -> str:
        return "spawn_subagent"

    @property
    def description(self) -> str:
        return "创建一个临时子 Agent 执行子任务，返回最终结果。"

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "task": {"type": "string", "description": "要交给子 Agent 执行的任务"},
                "model": {"type": "string", "description": "可选：指定子 Agent 使用的模型"},
            },
            "required": ["task"],
        }

    async def execute(self, **kwargs: Any) -> str:
        task = kwargs.get("task")
        model = kwargs.get("model", None)

        if not isinstance(task, str) or not task.strip():
            return "task 必须是非空字符串。"
        if model is not None and not isinstance(model, str):
            return "model 必须是字符串或不传。"

        try:
            provider = self.provider_factory(model)
        except Exception as exc:
            return f"创建子 Agent Provider 失败：{exc}"

        child_tools = ToolRegistry()
        tools_dict: dict[str, Tool] = getattr(self.tools_registry, "_tools", {}) or {}
        for tool in tools_dict.values():
            if getattr(tool, "name", None) == self.name:
                continue
            child_tools.register(tool)

        if self.current_depth + 1 < self.max_depth:
            child_tools.register(
                SpawnSubagentTool(
                    provider_factory=self.provider_factory,
                    tools_registry=child_tools,
                    workspace=self.workspace,
                    current_depth=self.current_depth + 1,
                    max_depth=self.max_depth,
                )
            )

        context = _SubagentContext("你是任务专员，完成任务直接输出结果")
        dummy_session = _DummySessionManager()

        agent = AgentLoop(
            provider=provider,
            tools=child_tools,
            context=context,
            session_manager=dummy_session,
            session_key=f"subagent:{self.current_depth + 1}",
            model=model,
            max_iterations=32,
        )

        try:
            return await agent.run(task)
        except Exception as exc:
            return f"子 Agent 执行失败：{exc}"

