from __future__ import annotations

import json
from typing import Any

from openai import AsyncOpenAI

from providers.base import LLMProvider, LLMResponse, ToolCallRequest


class OpenAICompatProvider(LLMProvider):
    """
    兼容 OpenAI Chat Completions 接口的 Provider。

    该实现面向“OpenAI 风格但不一定是 OpenAI 官方”的服务端，
    因此在请求构造和响应解析上做了两类兼容：
    - 只有在 tools 非空时才传 tools / tool_choice，避免部分兼容接口报参数错误；
    - 兼容 tool_call 或 message 顶层携带 reasoning_content 的情况，尽量保留模型的思考信息。
    """

    def __init__(self, api_key: str, base_url: str, model: str) -> None:
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.client = AsyncOpenAI(api_key=api_key, base_url=base_url)

    async def chat(self, messages: Any, tools: Any = None, model: Any = None) -> LLMResponse:
        request_model = model or self.model

        try:
            request_kwargs: dict[str, Any] = {
                "model": request_model,
                "messages": messages,
            }

            # 只有真的传入了工具定义时，才附带 tools / tool_choice。
            if tools:
                request_kwargs["tools"] = tools
                request_kwargs["tool_choice"] = "auto"

            response = await self.client.chat.completions.create(**request_kwargs)

            choice = response.choices[0] if getattr(response, "choices", None) else None
            if choice is None:
                return LLMResponse(
                    content="模型未返回任何 choice。",
                    tool_calls=[],
                    finish_reason="error",
                    usage=self._extract_usage(getattr(response, "usage", None)),
                )

            message = choice.message
            message_reasoning = getattr(message, "reasoning_content", None)
            tool_calls = self._convert_tool_calls(getattr(message, "tool_calls", None), message_reasoning)

            return LLMResponse(
                content=self._normalize_content(getattr(message, "content", None)),
                tool_calls=tool_calls,
                finish_reason=getattr(choice, "finish_reason", None) or "stop",
                usage=self._extract_usage(getattr(response, "usage", None)),
            )
        except Exception as exc:
            return LLMResponse(
                content=f"API 调用失败：{exc}",
                tool_calls=[],
                finish_reason="error",
                usage={},
            )

    def _convert_tool_calls(self, raw_tool_calls: Any, message_reasoning: str | None) -> list[ToolCallRequest]:
        tool_calls: list[ToolCallRequest] = []

        for tc in raw_tool_calls or []:
            function = getattr(tc, "function", None)
            arguments = self._parse_arguments(getattr(function, "arguments", {}))
            reasoning_content = getattr(tc, "reasoning_content", None) or message_reasoning

            tool_calls.append(
                ToolCallRequest(
                    id=getattr(tc, "id", "") or "",
                    name=getattr(function, "name", "") or "",
                    arguments=arguments,
                    reasoning_content=reasoning_content,
                )
            )

        return tool_calls

    def _parse_arguments(self, arguments: Any) -> dict:
        if isinstance(arguments, dict):
            return arguments

        if isinstance(arguments, str):
            try:
                parsed = json.loads(arguments)
                return parsed if isinstance(parsed, dict) else {"_raw": arguments}
            except json.JSONDecodeError:
                return {"_raw": arguments}

        return {}

    def _extract_usage(self, usage: Any) -> dict:
        if usage is None:
            return {}

        if isinstance(usage, dict):
            return usage

        if hasattr(usage, "model_dump"):
            dumped = usage.model_dump(exclude_none=True)
            return dumped if isinstance(dumped, dict) else {}

        result: dict[str, Any] = {}
        for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
            value = getattr(usage, key, None)
            if value is not None:
                result[key] = value
        return result

    def _normalize_content(self, content: Any) -> str | None:
        if content is None or isinstance(content, str):
            return content
        return str(content)

