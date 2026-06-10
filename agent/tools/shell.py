from __future__ import annotations

import asyncio
import os
import re
import subprocess
from typing import Any

from agent.tools.base import Tool


class ExecTool(Tool):
    def __init__(self, workspace: str = ".") -> None:
        self.workspace = os.path.abspath(workspace)
        self.deny_patterns: list[str] = [
            r"rm\s+.*-r",
            r"rm\s+-rf",
            r"rmdir\s+/s",
            r"format\s+",
            r"\bmkfs\b",
            r"\bshutdown\b",
            r"\breboot\b",
            r"\bsudo\s+",
            r"\bsu\b",
            r"chmod\s+777",
            r">\s*/dev/",
            r"wget\s+.*\|\s*sh",
            r"curl\s+.*\|\s*bash",
            r"\bnc\s+-l\b",
            r"\bncat\s+-l\b",
            r"\bdd\s+if=",
            r":\(\)\{.*\}",
        ]

    @property
    def name(self) -> str:
        return "exec"

    @property
    def description(self) -> str:
        return "在指定工作目录下执行 Shell 命令并返回输出结果（带安全拦截与超时）。"

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {"command": {"type": "string", "description": "要执行的 Shell 命令"}},
            "required": ["command"],
        }

    def _is_dangerous(self, command: str) -> str | None:
        for pattern in self.deny_patterns:
            if re.search(pattern, command, flags=re.IGNORECASE):
                return f"安全拦截：检测到危险命令模式 '{pattern}'"
        return None

    async def execute(self, **kwargs: Any) -> str:
        command = kwargs.get("command")
        if not isinstance(command, str) or not command.strip():
            return "command 必须是非空字符串。"

        blocked = self._is_dangerous(command)
        if blocked:
            return blocked

        try:
            proc = await asyncio.create_subprocess_shell(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=self.workspace,
            )

            try:
                stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=60)
            except asyncio.TimeoutError:
                try:
                    proc.kill()
                except Exception:
                    pass
                try:
                    await proc.communicate()
                except Exception:
                    pass
                return "命令执行超时（60秒），已终止"

            stdout = (stdout_b or b"").decode("utf-8", errors="replace").rstrip()
            stderr = (stderr_b or b"").decode("utf-8", errors="replace").rstrip()

            parts: list[str] = []
            if stdout:
                parts.append(stdout)
            if stderr:
                parts.append(f"标准错误:\n{stderr}")

            output = "\n".join(parts).strip()
            if len(output) > 10000:
                output = output[:10000] + "\n...(输出过长，已截断)"

            if output:
                output = f"{output}\n[退出码: {proc.returncode}]"
            else:
                output = f"[退出码: {proc.returncode}]"

            return output
        except Exception as exc:
            return f"命令执行失败：{exc}"

