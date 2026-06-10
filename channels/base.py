from __future__ import annotations

from abc import ABC, abstractmethod

from bus.queue import MessageBus, OutboundMessage


class Channel(ABC):
    def __init__(self, name: str, bus: MessageBus) -> None:
        self.name = name
        self.bus = bus

    @abstractmethod
    async def start(self) -> None:
        raise NotImplementedError

    @abstractmethod
    async def send(self, message: OutboundMessage) -> None:
        raise NotImplementedError

    async def stop(self) -> None:
        return None

