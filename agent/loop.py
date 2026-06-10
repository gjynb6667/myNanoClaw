from __future__ import annotations

import json
import os
from typing import Any

from agent.context import ContextBuilder
from agent.tools.registry import ToolRegistry
from providers.base import LLMProvider
try:
    from nanoclaw.session.manager import SessionManager
except ModuleNotFoundError:
    from session.manager import SessionManager


class AgentLoop:
    """
    AgentLoop 负责把“模型推理 + 工具执行 + 历史维护”串成一个完整回合。

    执行流程是：
    - 先由 ContextBuilder 生成 system prompt 与当前轮次消息；
    - 再反复调用模型；
    - 如果模型要求调用工具，就执行工具并把结果回填给模型；
    - 如果模型直接给出最终回答，则结束本轮并写入会话历史。

    同时内置一个简单的工具防爆机制，用于拦截高频重复调用。
    """

    def __init__(
        self,
        provider: LLMProvider,
        tools: ToolRegistry,
        context: ContextBuilder,
        session_manager: SessionManager,
        session_key: str = "cli:direct",
        model: str | None = None,
        max_iterations: int = 32,
    ) -> None:
        self.provider = provider
        self.tools = tools
        self.context = context
        self.session_manager = session_manager
        self.session_key = session_key
        self.model = model
        self.max_iterations = max_iterations
        self._tool_call_history: list[str] = []
        self._session_history: list[dict] = self.session_manager.get_history(self.session_key)
        self.consolidator = None  # 在整合压缩器之前先设为 None
        self._show_thinking = self._parse_bool_env("NANOCLAW_SHOW_THINKING", default=True)

    async def run(self, user_message: str) -> str:
        messages = self.context.build_messages(history=self._session_history, current_message=user_message)
        tool_definitions = self.tools.get_definitions()
        if messages and messages[-1].get("role") == "user":
            self.session_manager.save_message(self.session_key, messages[-1])

        for iteration in range(1, self.max_iterations + 1):
            if hasattr(self, 'consolidator') and self.consolidator:
                messages = await self.consolidator.maybe_consolidate(messages)
            self._log(f"NanoClaw(思考中) 第 {iteration}/{self.max_iterations} 轮…")
            response = await self.provider.chat(messages, tool_definitions, self.model)

            if response.finish_reason == "error":
                return response.content or "模型调用失败。"

            if response.has_tool_calls:
                if response.tool_calls[0].reasoning_content:
                    self._log("NanoClaw(思考) 已收到 reasoning_content（为避免接口兼容问题与冗长输出，这里不打印全文）。")

                assistant_message = self._build_tool_call_message(response.content, response.tool_calls)
                self._append_and_persist(messages, assistant_message)

                for tool_call in response.tool_calls:
                    args_json = json.dumps(tool_call.arguments, ensure_ascii=False, sort_keys=True)
                    self._log(f"NanoClaw(调用工具) {tool_call.name} {self._truncate(args_json, 500)}")
                    loop_check = self._check_tool_loop(tool_call.name, args_json)

                    if loop_check is not None:
                        self._log(f"NanoClaw(工具防爆) {loop_check}")
                        if "熔断" in loop_check:
                            return loop_check

                        messages.append(
                            {
                                "role": "tool",
                                "tool_call_id": tool_call.id,
                                "content": f"SYSTEM_ERROR: {loop_check}",
                            }
                        )
                        self.session_manager.save_message(self.session_key, messages[-1])
                        continue

                    tool_result = await self.tools.execute(tool_call.name, tool_call.arguments)
                    self._log(f"NanoClaw(工具完成) {tool_call.name}")
                    self._append_and_persist(
                        messages,
                        {
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": tool_result,
                        }
                    )

                continue

            final_content = response.content or ""
            self._append_and_persist(messages, {"role": "assistant", "content": final_content})
            self._save_to_history(messages)
            return final_content
        else:
            return "已超过最大迭代次数，任务可能陷入循环或超时。"

    def _check_tool_loop(self, tool_name: str, tool_args_json: str) -> str | None:
        signature = f"{tool_name}:{tool_args_json}"
        count = self._tool_call_history.count(signature)

        if count >= 20:
            return f"熔断：检测到工具 `{tool_name}` 正在高频重复调用，已停止执行。"
        if count >= 10:
            return f"警告：工具 `{tool_name}` 已多次重复调用，已跳过本次执行。"

        self._tool_call_history.append(signature)
        if len(self._tool_call_history) > 30:
            self._tool_call_history.pop(0)
        return None

    def _save_to_history(self, messages_snapshot: list[dict]) -> None:
        start_index = 1 + len(self._session_history)
        if start_index < len(messages_snapshot):
            self._session_history.extend(messages_snapshot[start_index:])

    def _build_tool_call_message(self, content: str | None, tool_calls: list[Any]) -> dict[str, Any]:
        assistant_message: dict[str, Any] = {
            "role": "assistant",
            "content": content,
            "tool_calls": [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.name,
                        "arguments": json.dumps(tc.arguments, ensure_ascii=False),
                    },
                }
                for tc in tool_calls
            ],
        }

        reasoning_content = tool_calls[0].reasoning_content if tool_calls else None
        if reasoning_content:
            assistant_message["reasoning_content"] = reasoning_content

        return assistant_message

    def clear_history(self) -> None:
        self._tool_call_history.clear()
        self._session_history.clear()
        self.session_manager.clear(self.session_key)

    def _log(self, text: str) -> None:
        if self._show_thinking:
            print(text, flush=True)

    def _append_and_persist(self, messages: list[dict], message: dict) -> None:
        messages.append(message)
        if message.get("role") != "system":
            self.session_manager.save_message(self.session_key, message)

    def _truncate(self, text: str, max_len: int) -> str:
        if len(text) <= max_len:
            return text
        return text[:max_len] + "…"

    def _parse_bool_env(self, key: str, default: bool) -> bool:
        value = os.getenv(key)
        if value is None:
            return default
        value = value.strip().lower()
        if value in {"1", "true", "yes", "y", "on"}:
            return True
        if value in {"0", "false", "no", "n", "off"}:
            return False
        return default
