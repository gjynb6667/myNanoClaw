from __future__ import annotations

import os
from datetime import datetime
from typing import Any


class ContextBuilder:
    def __init__(self, workspace: str, identity_file: str = "identity.md", skills_summary: str = "") -> None:
        self.workspace = os.path.abspath(workspace)
        self.identity_file = identity_file
        self.skills_summary = skills_summary

    def _load_identity(self) -> str:
        identity_path = os.path.join(self.workspace, self.identity_file)
        if not os.path.exists(identity_path):
            return "你是 NanoClaw，一个务实、可靠的编程助手。"

        try:
            with open(identity_path, "r", encoding="utf-8") as f:
                return f.read().strip()
        except Exception:
            return "你是 NanoClaw，一个务实、可靠的编程助手。"

    def _load_memory(self) -> str:
        memory_path = os.path.join(self.workspace, "workspace","memory", "MEMORY.md")
        if not os.path.exists(memory_path):
            return ""

        try:
            with open(memory_path, "r", encoding="utf-8") as f:
                return f.read().strip()
        except Exception:
            return ""

    def build_system_prompt(self) -> str:
        identity = self._load_identity()
        memory = self._load_memory()
        now = datetime.now().strftime("%Y-%m-%d %H:%M (%A)")

        parts: list[str] = [
            identity,
            "",
            f"当前时间：{now}",
            f"工作区路径：{self.workspace}",
        ]

        if memory:
            parts.extend(["", "长期记忆：", memory])
        parts += """
        \n\n## 记忆管理指引
当你在对话中发现以下类型的重要信息时，使用 write_file 工具更新 工作目录下的workspace/memory/MEMORY.md：
- 用户的姓名、职业、技术偏好
- 用户的项目信息和工作习惯
- 用户明确要求你记住的事情
- 用户纠正过你的错误（避免下次再犯）

更新时读取现有内容，在末尾追加新条目，保持 Markdown 列表格式。
不要记录琐碎的对话细节，只记录长期有价值的信息。
        """
        prompt = "\n".join(parts).strip()
        if self.skills_summary:
            prompt += f"\n\n## 可用技能\n{self.skills_summary}"
        return prompt

    def build_messages(self, history: Any = None, current_message: str = "") -> list[dict]:
        messages: list[dict[str, Any]] = [{"role": "system", "content": self.build_system_prompt()}]

        if history:
            messages.extend(list(history))

        if current_message != "":
            messages.append({"role": "user", "content": current_message})

        return messages
