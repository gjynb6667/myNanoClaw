from __future__ import annotations

import asyncio
from typing import Any

from ddgs import DDGS

from agent.tools.base import Tool


class WebSearchTool(Tool):
    @property
    def name(self) -> str:
        return "web_search"

    @property
    def description(self) -> str:
        return "搜索互联网获取最新信息。当你需要查询实时信息、最新新闻或不确定的知识时使用。"

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "搜索关键词"},
                "max_results": {"type": "integer", "description": "最多返回几条结果", "default": 5},
            },
            "required": ["query"],
        }

    async def execute(self, **kwargs: Any) -> str:
        query = kwargs.get("query")
        max_results = kwargs.get("max_results", 5)

        if not isinstance(query, str) or not query.strip():
            return "query 必须是非空字符串。"

        if not isinstance(max_results, int):
            return "max_results 必须是整数。"

        if max_results <= 0:
            return "max_results 必须大于 0。"

        try:
            def _search() -> list[dict]:
                with DDGS() as ddgs:
                    return list(ddgs.text(query, max_results=max_results))

            results = await asyncio.to_thread(_search)
            if not results:
                return "未找到相关结果"

            chunks: list[str] = []
            for i, item in enumerate(results, start=1):
                title = item.get("title") or ""
                href = item.get("href") or ""
                body = item.get("body") or ""
                chunks.append(f"### {i}. {title}\n链接: {href}\n{body}\n")

            output = "\n".join(chunks).strip()
            if len(output) > 8000:
                output = output[:8000] + "\n...(输出过长，已截断)"
            return output
        except Exception as exc:
            return f"搜索出错: {exc}"

