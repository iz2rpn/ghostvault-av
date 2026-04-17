from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Callable

from ghostvault.core.common import DecodedPayload, ValidationError, ensure_dir
from ghostvault.core.protocol import defragment_stream, parse_envelope
from ghostvault.protocols import build_registry


ProgressCallback = Callable[[float, str], None]


class DecodeManager:
    def __init__(self, logger: logging.Logger) -> None:
        self.logger = logger
        self.registry = build_registry()

    def decode(self, protocol_name: str, password: str, options: dict[str, Any], progress: ProgressCallback | None = None) -> DecodedPayload:
        extracted = self.registry.get(protocol_name).decode(options, progress)
        _stream_id, envelope = defragment_stream(extracted["payload"])
        decoded = parse_envelope(envelope, password)
        self.logger.info("Decode completato: %s bytes ricostruiti", len(decoded.data))
        self.logger.info("SHA-256 verificato: %s", decoded.metadata.original_sha256)
        return decoded

    def autodetect_and_decode(self, password: str, options: dict[str, Any], progress: ProgressCallback | None = None) -> tuple[str, DecodedPayload]:
        last_error: Exception | None = None
        for protocol in self.registry.autodetect(options):
            try:
                return protocol.name, self.decode(protocol.name, password, options, progress)
            except Exception as exc:
                last_error = exc
        raise ValidationError(f"Auto-detect fallito: {last_error}") from last_error

    def write_output(self, decoded: DecodedPayload, output_dir: str) -> str:
        out_dir = ensure_dir(output_dir)
        output_path = Path(out_dir) / decoded.metadata.original_name
        output_path.write_bytes(decoded.data)
        return str(output_path)

