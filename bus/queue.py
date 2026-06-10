from __future__ import annotations

import asyncio
from dataclasses import dataclass


@dataclass(slots=True)
class InboundMessage:
    channel: str
    sender_id: str
    chat_id: str
    content: str
    raw: dict | None = None


@dataclass(slots=True)
class OutboundMessage:
    channel: str
    chat_id: str
    content: str
    reply_to: str | None = None


class MessageBus:
    def __init__(self) -> None:
        self.inbound_queue: asyncio.Queue[InboundMessage] = asyncio.Queue()
        self.outbound_queue: asyncio.Queue[OutboundMessage] = asyncio.Queue()

    async def publish_inbound(self, msg: InboundMessage) -> None:
        await self.inbound_queue.put(msg)

    async def consume_inbound(self) -> InboundMessage:
        return await self.inbound_queue.get()

    async def publish_outbound(self, msg: OutboundMessage) -> None:
        await self.outbound_queue.put(msg)

    async def consume_outbound(self) -> OutboundMessage:
        return await self.outbound_queue.get()

