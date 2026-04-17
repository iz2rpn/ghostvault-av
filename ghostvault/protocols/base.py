from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from ghostvault.core.common import CapacityReport


class ProtocolBase(ABC):
    name: str
    carrier_kind: str

    @abstractmethod
    def estimate_capacity(self, options: dict[str, Any]) -> CapacityReport:
        raise NotImplementedError

    @abstractmethod
    def encode(self, payload: bytes, options: dict[str, Any], progress: callable | None = None) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def decode(self, options: dict[str, Any], progress: callable | None = None) -> dict[str, Any]:
        raise NotImplementedError


class ProtocolRegistry:
    def __init__(self) -> None:
        self._protocols: dict[str, ProtocolBase] = {}

    def register(self, protocol: ProtocolBase) -> None:
        self._protocols[protocol.name] = protocol

    def get(self, name: str) -> ProtocolBase:
        return self._protocols[name]

    def names(self) -> list[str]:
        return sorted(self._protocols)

    def autodetect(self, options: dict[str, Any]) -> list[ProtocolBase]:
        carrier_kind = options.get("carrier_kind")
        return [protocol for protocol in self._protocols.values() if protocol.carrier_kind == carrier_kind or carrier_kind == "any"]


