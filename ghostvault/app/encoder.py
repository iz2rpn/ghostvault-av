from __future__ import annotations

import logging
import secrets
from pathlib import Path
from typing import Any, Callable

from ghostvault.core.common import CompressionKind, PayloadInput, file_to_payload, sha256_hex, text_to_payload
from ghostvault.core.protocol import build_envelope, fragment_stream
from ghostvault.protocols import build_registry


ProgressCallback = Callable[[float, str], None]


class EncodeManager:
    def __init__(self, logger: logging.Logger) -> None:
        self.logger = logger
        self.registry = build_registry()

    def make_payload(self, text: str | None = None, file_path: str | None = None) -> PayloadInput:
        if file_path:
            return file_to_payload(file_path)
        if text is not None:
            return text_to_payload(text)
        raise ValueError("Occorre fornire un testo o un file.")

    def estimate_capacity(self, protocol_name: str, options: dict[str, Any]) -> Any:
        return self.registry.get(protocol_name).estimate_capacity(options)

    def encode(self, protocol_name: str, payload_input: PayloadInput, password: str, options: dict[str, Any], progress: ProgressCallback | None = None) -> dict[str, Any]:
        stream_id = secrets.randbits(32)
        compression = CompressionKind(options.get("compression", CompressionKind.ZLIB.value))
        self.logger.info("Input size: %s bytes", len(payload_input.data))
        envelope = build_envelope(payload_input, password, compression, protocol_name, stream_id, flags={"carrier_options": options.get("flags", {})})
        packet_stream = fragment_stream(envelope, stream_id, chunk_size=int(options.get("chunk_size", 4096)), redundancy=bool(options.get("redundancy", False)))
        self.logger.info("SHA-256 originale: %s", sha256_hex(payload_input.data))
        self.logger.info("Size after compression/encryption/framing: %s bytes", len(packet_stream))
        self.logger.info("Protocollo scelto: %s", protocol_name)
        result = self.registry.get(protocol_name).encode(packet_stream, options, progress)
        result["stream_size"] = len(packet_stream)
        result["envelope_size"] = len(envelope)
        result["input_name"] = payload_input.name
        result["output_hint"] = options.get("output_video") or options.get("output_audio") or options.get("output_dir")
        return result


def build_default_encode_options(output_dir: str) -> dict[str, Any]:
    temp_dir = Path(output_dir)
    temp_dir.mkdir(parents=True, exist_ok=True)
    return {"carrier_temp": str(temp_dir / "carrier_temp.avi")}

