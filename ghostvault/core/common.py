"""Shared models, constants, and generic helpers used across the project."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any
import hashlib
import logging
import os


APP_NAME = "GhostVault AV"
APP_VERSION = "1.0.0"
FORMAT_MAGIC = b"GVA1"
FORMAT_VERSION = 1
BLOCK_HEADER_MAGIC = b"BLK1"
PBKDF2_ITERATIONS = 200_000
DEFAULT_CHUNK_SIZE = 4096


class CompressionKind(str, Enum):
    """Supported payload compression algorithms."""

    NONE = "none"
    ZLIB = "zlib"
    LZMA = "lzma"


class InputKind(str, Enum):
    """Logical payload input type."""

    TEXT = "text"
    FILE = "file"


class CarrierKind(str, Enum):
    """Logical carrier families supported by the app."""

    VIDEO = "video"
    AUDIO = "audio"
    IMAGES = "images"
    HYBRID = "hybrid"
    VISUAL = "visual"
    SSTV = "sstv"


class StegoError(Exception):
    """Base exception for steganography pipeline failures."""


class CapacityError(StegoError):
    """Raised when requested payload does not fit in target carrier."""


class ValidationError(StegoError):
    """Raised when decoding/validation fails for format, crypto, or integrity checks."""


@dataclass(slots=True)
class PayloadInput:
    """Payload loaded from text or file before compression/encryption."""

    kind: InputKind
    data: bytes
    name: str = "message.txt"
    media_type: str = "application/octet-stream"


@dataclass(slots=True)
class CryptoBundle:
    """Encrypted blob plus KDF/AES parameters required for decryption."""

    salt: bytes
    nonce: bytes
    ciphertext: bytes


@dataclass(slots=True)
class EnvelopeMetadata:
    """Serializable metadata associated with the protected payload."""

    input_kind: str
    original_name: str
    original_size: int
    original_sha256: str
    compression: str
    protocol_name: str
    stream_id: int
    flags: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class DecodedPayload:
    """Decoded payload bytes and their recovered metadata."""

    metadata: EnvelopeMetadata
    data: bytes


@dataclass(slots=True)
class CapacityReport:
    """Computed capacity and overhead details for a specific protocol/carrier."""

    protocol: str
    carrier_kind: str
    raw_capacity_bytes: int
    overhead_bytes: int
    usable_capacity_bytes: int
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class TaskProgress:
    """Generic progress message exchanged between workers and UI."""

    percent: float
    message: str
    payload: dict[str, Any] = field(default_factory=dict)


def sha256_hex(data: bytes) -> str:
    """Return SHA-256 hex digest for raw bytes."""
    return hashlib.sha256(data).hexdigest()


def ensure_dir(path: str | os.PathLike[str]) -> Path:
    """Create a directory (and parents) if needed, then return it as ``Path``."""
    resolved = Path(path)
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def file_to_payload(path: str | os.PathLike[str]) -> PayloadInput:
    """Load a file from disk into a ``PayloadInput`` object."""
    src = Path(path)
    return PayloadInput(kind=InputKind.FILE, data=src.read_bytes(), name=src.name)


def text_to_payload(text: str) -> PayloadInput:
    """Encode UTF-8 text into a ``PayloadInput`` object."""
    return PayloadInput(kind=InputKind.TEXT, data=text.encode("utf-8"), name="message.txt", media_type="text/plain")


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure and return the project logger."""
    logger = logging.getLogger(APP_NAME)
    if not logger.handlers:
        logger.setLevel(level)
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        logger.addHandler(handler)
    logger.setLevel(level)
    return logger

