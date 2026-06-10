from __future__ import annotations

import os
import re
import sys
from typing import Any
from urllib.parse import urlparse

import html2text
import httpx

try:
    from agent.tools.base import Tool
except ModuleNotFoundError:
    # 兼容“直接运行当前文件”时的导入场景，此时需要把项目根目录补进 sys.path。
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    from agent.tools.base import Tool


class WebFetchTool(Tool):
    @property
    def name(self) -> str:
        return "web_fetch"

    @property
    def description(self) -> str:
        return (
            "抓取指定 URL 的网页内容。当你需要阅读某个具体网页的详细内容时使用。"
            "通常配合 web_search 工具先搜索再抓取。"
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {"url": {"type": "string", "description": "要抓取的网页 URL"}},
            "required": ["url"],
        }

    async def execute(self, **kwargs: Any) -> str:
        url = kwargs.get("url")
        if not isinstance(url, str) or not url.strip():
            return "url 必须是非空字符串。"

        try:
            parsed = urlparse(url)
        except Exception as exc:
            return f"URL 格式有问题：{exc}"

        scheme = (parsed.scheme or "").lower()
        if scheme not in {"http", "https"}:
            return "安全拦截：只允许 http/https 协议"

        if not parsed.netloc:
            return "URL 格式有问题：缺少域名"

        try:
            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                )
            }

            async with httpx.AsyncClient(timeout=15, follow_redirects=True, headers=headers) as client:
                response = await client.get(url)

            if response.status_code < 200 or response.status_code >= 300:
                return f"抓取失败：HTTP {response.status_code}"

            h = html2text.HTML2Text()
            h.ignore_links = False
            h.ignore_images = True
            h.body_width = 0

            text = h.handle(response.text or "")
            text = re.sub(r"\n{3,}", "\n\n", text).strip()

            if len(text) > 12000:
                text = text[:12000] + "\n...(内容过长，已截断)"

            return text or "(空内容)"
        except Exception as exc:
            return f"抓取出错: {exc}"
