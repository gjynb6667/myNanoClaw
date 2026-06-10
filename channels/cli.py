from __future__ import annotations

import asyncio
from typing import Any, Callable

from bus.queue import InboundMessage, MessageBus, OutboundMessage
from channels.base import Channel


class CLIChannel(Channel):
    def __init__(self, bus: MessageBus) -> None:
        super().__init__(name="cli", bus=bus)
        self._response_event = asyncio.Event()
        self.tool_names: list[str] = []
        self._clear_callback: Callable[[], Any] | None = None

    async def start(self) -> None:
        while True:
            user_input = await asyncio.to_thread(input, "你> ")
            user_input = user_input.strip()

            if not user_input:
                continue

            if user_input == "/exit":
                return

            if user_input == "/clear":
                if self._clear_callback is not None:
                    try:
                        result = self._clear_callback()
                        if asyncio.iscoroutine(result):
                            await result
                    except Exception:
                        pass
                print("已清空历史。")
                continue

            if user_input == "/tools":
                tools_text = ", ".join(self.tool_names) if self.tool_names else "(无)"
                print(f"可用工具：{tools_text}")
                continue

            self._response_event.clear()
            msg = InboundMessage(
                channel="cli",
                sender_id="local",
                chat_id="direct",
                content=user_input,
            )
            await self.bus.publish_inbound(msg)
            await self._response_event.wait()

    async def send(self, message: OutboundMessage) -> None:
        print(f"🤖 {message.content}")
        self._response_event.set()

