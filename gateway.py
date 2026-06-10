from __future__ import annotations

import asyncio
from typing import Callable

from agent.loop import AgentLoop
from bus.queue import MessageBus, OutboundMessage
from channels.base import Channel


class Gateway:
    def __init__(
        self,
        bus: MessageBus,
        channels: list[Channel],
        agent_factory: Callable[[str], AgentLoop],
    ) -> None:
        self.bus = bus
        self.channels = channels
        self.agent_factory = agent_factory
        self._agents: dict[str, AgentLoop] = {}
        self._channel_map: dict[str, Channel] = {c.name: c for c in channels}

    async def run(self) -> None:
        channel_tasks: dict[asyncio.Task, Channel] = {}
        for channel in self.channels:
            channel_tasks[asyncio.create_task(self._run_channel(channel))] = channel

        inbound_task = asyncio.create_task(self._process_inbound())
        outbound_task = asyncio.create_task(self._dispatch_outbound())

        try:
            while True:
                done, _ = await asyncio.wait(
                    set(channel_tasks.keys()) | {inbound_task, outbound_task},
                    return_when=asyncio.FIRST_COMPLETED,
                )

                if inbound_task in done or outbound_task in done:
                    break

                for t in list(done):
                    channel = channel_tasks.pop(t, None)
                    if channel is None:
                        continue
                    result = t.result()
                    if channel.name == "cli":
                        return
                    if isinstance(result, Exception):
                        print(f"[!] channel crashed: {channel.name}: {result}", flush=True)
                    else:
                        print(f"[!] channel stopped: {channel.name}", flush=True)
        finally:
            for t in list(channel_tasks.keys()) + [inbound_task, outbound_task]:
                if not t.done():
                    t.cancel()
            await asyncio.gather(*list(channel_tasks.keys()), inbound_task, outbound_task, return_exceptions=True)
            await self.shutdown()

    async def _run_channel(self, channel: Channel) -> Exception | None:
        try:
            await channel.start()
            return None
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            return exc

    async def _process_inbound(self) -> None:
        while True:
            msg = await self.bus.consume_inbound()
            session_key = f"{msg.channel}:{msg.sender_id}"

            agent = self._agents.get(session_key)
            if agent is None:
                agent = self.agent_factory(session_key)
                self._agents[session_key] = agent

            try:
                content = await agent.run(msg.content)
            except Exception as exc:
                content = f"处理消息时出错：{exc}"

            await self.bus.publish_outbound(
                OutboundMessage(
                    channel=msg.channel,
                    chat_id=msg.chat_id,
                    content=content,
                )
            )

    async def _dispatch_outbound(self) -> None:
        while True:
            msg = await self.bus.consume_outbound()
            channel = self._channel_map.get(msg.channel)
            if channel is None:
                continue
            await channel.send(msg)

    async def shutdown(self) -> None:
        for c in self.channels:
            try:
                await c.stop()
            except Exception:
                continue
        self._agents.clear()
