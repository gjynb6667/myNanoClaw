from __future__ import annotations

import os
from typing import Any

from agent.tools.base import Tool


class _WorkspaceGuard:
    """
    工作区路径守卫。

    该类将 workspace 规范化为可用于 startswith 判断的前缀，并提供统一的路径解析逻辑：
    - 只允许访问 workspace 内的路径；
    - 将用户输入当作相对路径拼到 workspace 下，再做 abspath 消除 ../ 等路径片段；
    - 如果解析后的绝对路径不在 workspace 前缀下，则直接拦截。
    """

    def __init__(self, workspace: str) -> None:
        workspace_abs = os.path.abspath(workspace)
        workspace_abs = os.path.normcase(workspace_abs)
        if not workspace_abs.endswith(os.path.sep):
            workspace_abs += os.path.sep
        self.workspace = workspace_abs

    def resolve(self, user_input_path: str) -> str | None:
        absolute_path = os.path.abspath(os.path.join(self.workspace, user_input_path))
        absolute_path = os.path.normcase(absolute_path)
        if not absolute_path.startswith(self.workspace):
            return None
        return absolute_path


class ReadFileTool(Tool):
    """
    ReadFileTool —— 读取本地文件内容。

    设计目标：
    - 将文件读取能力封装成可被统一调度的 Tool；
    - 强制限定访问范围在 workspace 内，避免通过 ../../ 等方式越权读取；
    - 对超长输出做截断，避免把大文件原样塞回模型上下文。
    """

    def __init__(self, workspace: str) -> None:
        self._guard = _WorkspaceGuard(workspace)

    @property
    def name(self) -> str:
        return "read_file"

    @property
    def description(self) -> str:
        return "读取工作区内的本地文件内容，超长内容会自动截断。"

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {"file_path": {"type": "string", "description": "相对工作区的文件路径"}},
            "required": ["file_path"],
        }

    async def execute(self, **kwargs: Any) -> str:
        file_path = kwargs.get("file_path")
        if not isinstance(file_path, str) or not file_path.strip():
            return "file_path 必须是非空字符串。"

        absolute_path = self._guard.resolve(file_path)
        if absolute_path is None:
            return "已拦截：路径不在 workspace 内。"

        try:
            with open(absolute_path, "r", encoding="utf-8") as f:
                content = f.read()
        except FileNotFoundError:
            return f"文件不存在：{file_path}"
        except IsADirectoryError:
            return f"目标是目录，无法读取：{file_path}"
        except UnicodeDecodeError:
            return f"文件不是 UTF-8 文本或包含非法字符：{file_path}"
        except Exception as exc:
            return f"读取失败：{file_path}，错误：{exc}"

        if len(content) > 16000:
            content = content[:16000] + "\n...(内容过长，已截断)"
        return content


class WriteFileTool(Tool):
    """
    WriteFileTool —— 写入本地文件内容。

    行为：
    - 仅允许写入 workspace 内的路径；
    - 自动创建父目录（exist_ok=True）；
    - 以 UTF-8 写入文本内容，覆盖目标文件。
    """

    def __init__(self, workspace: str) -> None:
        self._guard = _WorkspaceGuard(workspace)

    @property
    def name(self) -> str:
        return "write_file"

    @property
    def description(self) -> str:
        return "在工作区内写入本地文件内容，自动创建父目录。"

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "相对工作区的文件路径"},
                "content": {"type": "string", "description": "要写入的文本内容（UTF-8）"},
            },
            "required": ["file_path", "content"],
        }

    async def execute(self, **kwargs: Any) -> str:
        file_path = kwargs.get("file_path")
        content = kwargs.get("content")
        if not isinstance(file_path, str) or not file_path.strip():
            return "file_path 必须是非空字符串。"
        if not isinstance(content, str):
            return "content 必须是字符串。"

        absolute_path = self._guard.resolve(file_path)
        if absolute_path is None:
            return "已拦截：路径不在 workspace 内。"

        try:
            parent_dir = os.path.dirname(absolute_path)
            if parent_dir:
                os.makedirs(parent_dir, exist_ok=True)
            with open(absolute_path, "w", encoding="utf-8") as f:
                f.write(content)
        except IsADirectoryError:
            return f"目标是目录，无法写入：{file_path}"
        except Exception as exc:
            return f"写入失败：{file_path}，错误：{exc}"

        return "写入成功"


class ListDirTool(Tool):
    """
    ListDirTool —— 列出目录内容。

    输出约定：
    - 目录：名称以 / 结尾；
    - 文件：输出“文件名 + 大小”；
    - 所有条目按名称排序。
    """

    def __init__(self, workspace: str) -> None:
        self._guard = _WorkspaceGuard(workspace)

    @property
    def name(self) -> str:
        return "list_dir"

    @property
    def description(self) -> str:
        return "列出工作区内目录的内容，目录以 / 结尾，文件显示大小，按名称排序。"

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {"dir_path": {"type": "string", "description": "相对工作区的目录路径"}},
            "required": ["dir_path"],
        }

    async def execute(self, **kwargs: Any) -> str:
        dir_path = kwargs.get("dir_path")
        if not isinstance(dir_path, str) or not dir_path.strip():
            return "dir_path 必须是非空字符串。"

        absolute_path = self._guard.resolve(dir_path)
        if absolute_path is None:
            return "已拦截：路径不在 workspace 内。"

        try:
            entries = os.listdir(absolute_path)
        except FileNotFoundError:
            return f"目录不存在：{dir_path}"
        except NotADirectoryError:
            return f"目标不是目录：{dir_path}"
        except Exception as exc:
            return f"列目录失败：{dir_path}，错误：{exc}"

        lines: list[str] = []
        for name in sorted(entries):
            full_path = os.path.join(absolute_path, name)
            try:
                if os.path.isdir(full_path):
                    lines.append(f"{name}/")
                else:
                    size = os.path.getsize(full_path)
                    lines.append(f"{name}\t{size}")
            except Exception:
                lines.append(f"{name}\t<无法获取信息>")

        return "\n".join(lines) if lines else "(空目录)"

