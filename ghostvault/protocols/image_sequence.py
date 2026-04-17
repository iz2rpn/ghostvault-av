from __future__ import annotations

import struct

import cv2
import numpy as np

from ghostvault.core.capacity import estimate_image_sequence_capacity
from ghostvault.carriers.images import iter_image_sequence, list_image_sequence, probe_image_sequence
from ghostvault.core.common import CapacityError, StegoError, ensure_dir
from ghostvault.protocols.base import ProtocolBase
from ghostvault.core.stego_bits import BitCollector, bytes_to_bits


class ImageSequenceProtocol(ProtocolBase):
    name = "image_sequence"
    carrier_kind = "images"

    def estimate_capacity(self, options: dict) -> object:
        meta = probe_image_sequence(options["input_dir"])
        return estimate_image_sequence_capacity(
            meta["image_count"],
            meta["width"],
            meta["height"],
            lsb_count=int(options.get("lsb_count", 1)),
        )

    def encode(self, payload: bytes, options: dict, progress: callable | None = None) -> dict:
        meta = probe_image_sequence(options["input_dir"])
        lsb_count = int(options.get("lsb_count", 1))
        report = estimate_image_sequence_capacity(
            meta["image_count"],
            meta["width"],
            meta["height"],
            lsb_count=lsb_count,
        )
        packet = struct.pack(">Q", len(payload)) + payload
        bits = bytes_to_bits(packet)
        if len(bits) > report.raw_capacity_bytes * 8:
            raise CapacityError("Capacita sequenza immagini insufficiente.")

        output_dir = ensure_dir(options["output_dir"])
        prefix = options.get("prefix", "frame")
        bit_index = 0
        total_images = meta["image_count"]

        for idx, (_in_path, frame) in enumerate(iter_image_sequence(options["input_dir"])):
            mutable = frame.copy()
            flat = mutable.reshape(-1)
            for channel_bit in range(lsb_count):
                if bit_index >= len(bits):
                    break
                take = min(len(bits) - bit_index, len(flat))
                mask = ~(1 << channel_bit) & 0xFF
                flat[:take] = (flat[:take] & mask) | (bits[bit_index:bit_index + take] << channel_bit)
                bit_index += take
            out_path = output_dir / f"{prefix}_{idx:05d}.png"
            if not cv2.imwrite(str(out_path), mutable):
                raise StegoError(f"Impossibile scrivere l'immagine: {out_path}")
            if progress:
                progress((idx + 1) / max(1, total_images) * 100.0, f"Embedding immagine {idx + 1}/{total_images}")

        if bit_index < len(bits):
            raise CapacityError("Payload non completamente scritto nella sequenza.")
        return {"output_dir": str(output_dir), "image_count": meta["image_count"], "capacity": report}

    def decode(self, options: dict, progress: callable | None = None) -> dict:
        files = list_image_sequence(options["input_dir"])
        lsb_count = int(options.get("lsb_count", 1))
        collector = BitCollector()
        size_bytes = bytearray()
        payload = bytearray()
        expected_len: int | None = None

        for idx, path in enumerate(files):
            frame = cv2.imread(str(path), cv2.IMREAD_COLOR)
            if frame is None:
                raise StegoError(f"Immagine non leggibile: {path}")
            flat = frame.reshape(-1)
            for channel_bit in range(lsb_count):
                bit_plane = ((flat >> channel_bit) & 1).astype(np.uint8)
                for bit in bit_plane:
                    packed = collector.push_bit(int(bit))
                    if not packed:
                        continue
                    if expected_len is None:
                        size_bytes.extend(packed)
                        if len(size_bytes) == 8:
                            expected_len = struct.unpack(">Q", bytes(size_bytes))[0]
                            if expected_len == 0:
                                return {"payload": b"", "image_count": len(files)}
                    elif len(payload) < expected_len:
                        payload.extend(packed)
                        if len(payload) >= expected_len:
                            return {"payload": bytes(payload[:expected_len]), "image_count": len(files)}
            if progress:
                progress((idx + 1) / max(1, len(files)) * 100.0, f"Lettura immagine {idx + 1}/{len(files)}")

        if expected_len is None:
            raise StegoError("Nessun dato estraibile dalla sequenza immagini.")
        if len(payload) < expected_len:
            raise StegoError("Payload immagini incompleto.")
        return {"payload": bytes(payload[:expected_len]), "image_count": len(files)}

