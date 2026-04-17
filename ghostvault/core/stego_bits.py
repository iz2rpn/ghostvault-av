from __future__ import annotations

import numpy as np


def bytes_to_bits(data: bytes) -> np.ndarray:
    return np.unpackbits(np.frombuffer(data, dtype=np.uint8))


def bits_to_bytes(bits: np.ndarray) -> bytes:
    return np.packbits(bits.astype(np.uint8)).tobytes()


class BitCollector:
    """Collect bits incrementally and emit bytes when available."""

    def __init__(self) -> None:
        self._buffer: list[int] = []

    def push_bit(self, bit: int) -> bytes:
        self._buffer.append(1 if bit else 0)
        if len(self._buffer) == 8:
            value = 0
            for current in self._buffer:
                value = (value << 1) | current
            self._buffer.clear()
            return bytes([value])
        return b""


