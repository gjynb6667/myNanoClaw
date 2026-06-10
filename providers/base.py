from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class ToolCallRequest:
    id: str
    name: str
    arguments: dict
    reasoning_content: str | None = None


@dataclass(slots=True)
class LLMResponse:
    content: str | None
    tool_calls: list[ToolCallRequest]
    finish_reason: str = "stop"
    usage: dict = field(default_factory=dict)

    @property
    def has_tool_calls(self) -> bool:
        return bool(self.tool_calls)


class LLMProvider(ABC):
    @abstractmethod
    async def chat(self, messages: Any, tools: Any = None, model: Any = None) -> LLMResponse:
        raise NotImplementedError

