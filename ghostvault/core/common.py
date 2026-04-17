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
    NONE = "none"
    ZLIB = "zlib"
    LZMA = "lzma"


class InputKind(str, Enum):
    TEXT = "text"
    FILE = "file"


class CarrierKind(str, Enum):
    VIDEO = "video"
    AUDIO = "audio"
    IMAGES = "images"
    HYBRID = "hybrid"
    VISUAL = "visual"
    SSTV = "sstv"


class StegoError(Exception):
    pass


class CapacityError(StegoError):
    pass


class ValidationError(StegoError):
    pass


@dataclass(slots=True)
class PayloadInput:
    kind: InputKind
    data: bytes
    name: str = "message.txt"
    media_type: str = "application/octet-stream"


@dataclass(slots=True)
class CryptoBundle:
    salt: bytes
    nonce: bytes
    ciphertext: bytes


@dataclass(slots=True)
class EnvelopeMetadata:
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
    metadata: EnvelopeMetadata
    data: bytes


@dataclass(slots=True)
class CapacityReport:
    protocol: str
    carrier_kind: str
    raw_capacity_bytes: int
    overhead_bytes: int
    usable_capacity_bytes: int
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class TaskProgress:
    percent: float
    message: str
    payload: dict[str, Any] = field(default_factory=dict)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def ensure_dir(path: str | os.PathLike[str]) -> Path:
    resolved = Path(path)
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def file_to_payload(path: str | os.PathLike[str]) -> PayloadInput:
    src = Path(path)
    return PayloadInput(kind=InputKind.FILE, data=src.read_bytes(), name=src.name)


def text_to_payload(text: str) -> PayloadInput:
    return PayloadInput(kind=InputKind.TEXT, data=text.encode("utf-8"), name="message.txt", media_type="text/plain")


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger(APP_NAME)
    if not logger.handlers:
        logger.setLevel(level)
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        logger.addHandler(handler)
    logger.setLevel(level)
    return logger

