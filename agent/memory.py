from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Any

from providers.base import LLMProvider


class MemoryConsolidation:
    def __init__(self, provider: LLMProvider, workspace: str, token_budget: int = 6000) -> None:
        self.provider = provider
        self.workspace = os.path.abspath(workspace)
        self.token_budget = token_budget

    def estimate_tokens(self, messages: list[dict]) -> int:
        total = 0
        for msg in messages:
            try:
                total += len(json.dumps(msg, ensure_ascii=False)) // 2
            except Exception:
                continue
        return total

    async def maybe_consolidate(self, messages: list[dict]) -> list[dict]:
        if self.estimate_tokens(messages) <= self.token_budget:
            return messages
        print(f"\n  🗜️ Token 预算超出（{self.estimate_tokens(messages)}/{self.token_budget}），正在压缩...")
        if not messages:
            return messages

        head = messages[:1]
        tail = messages[-6:] if len(messages) > 1 else []
        old_messages = messages[1:-6] if len(messages) > 7 else []

        if not old_messages:
            return messages

        summary = await self._summarize(old_messages)
        self._save_to_history(summary, original_count=len(old_messages))

        condensed = head + [{"role": "system", "content": f"[历史摘要]: {summary}"}] + tail
        return condensed

    async def _summarize(self, messages: list[dict]) -> str:
        text = "\n".join(json.dumps(m, ensure_ascii=False) for m in messages)
        prompt = (
            "请用 3-5 句话概括以下对话的关键信息，保留重要的事实和结论，"
            "省略过程细节和寒暄。只输出摘要，不要其他内容。"
        )

        try:
            resp = await self.provider.chat(
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": text},
                ],
                tools=None,
                model=None,
            )
            if resp.finish_reason == "error":
                return "（摘要生成失败，旧消息已丢弃）"
            return (resp.content or "").strip() or "（摘要生成失败，旧消息已丢弃）"
        except Exception:
            return "（摘要生成失败，旧消息已丢弃）"

    def _save_to_history(self, summary: str, original_count: int) -> None:
        history_path = os.path.join(self.workspace, "memory", "HISTORY.md")
        os.makedirs(os.path.dirname(history_path), exist_ok=True)

        now = datetime.now().strftime("%Y-%m-%d %H:%M (%A)")
        block = f"## {now}\n压缩了 {original_count} 条旧消息\n\n{summary}\n\n---\n"

        with open(history_path, "a", encoding="utf-8") as f:
            f.write(block)

