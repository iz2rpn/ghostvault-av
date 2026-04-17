from __future__ import annotations

from pathlib import Path
import math
import struct

import cv2
import numpy as np

from ghostvault.core.common import CapacityError, StegoError, ensure_dir
from ghostvault.protocols.base import ProtocolBase


class SSTVLikeProtocol(ProtocolBase):
    name = "sstv_like"
    carrier_kind = "sstv"

    def estimate_capacity(self, options: dict) -> object:
        width = int(options.get("width", 512))
        height = int(options.get("height", 512))
        raw_bytes = (width * height) // 8
        return {"protocol": self.name, "carrier_kind": "sstv", "raw_capacity_bytes": raw_bytes, "usable_capacity_bytes": max(0, raw_bytes - 256)}

    def encode(self, payload: bytes, options: dict, progress: callable | None = None) -> dict:
        width = int(options.get("width", 512))
        height = int(options.get("height", 512))
        out_dir = ensure_dir(options.get("output_dir", "sstv_output"))
        packet = struct.pack(">Q", len(payload)) + payload
        bits = np.unpackbits(np.frombuffer(packet, dtype=np.uint8))
        if len(bits) > width * height:
            raise CapacityError("CapacitÃ  SSTV-like insufficiente.")
        y, x = np.mgrid[0:height, 0:width]
        base = np.zeros((height, width, 3), dtype=np.uint8)
        base[..., 0] = (127.5 + 127.5 * np.sin(x * 0.025)).astype(np.uint8)
        base[..., 1] = (127.5 + 127.5 * np.sin(y * 0.03 + math.pi / 2)).astype(np.uint8)
        base[..., 2] = (127.5 + 127.5 * np.sin((x + y) * 0.02)).astype(np.uint8)
        flat = base.reshape(-1, 3)
        flat[: len(bits), 0] = np.where(bits == 1, 255, 0)
        image_path = str(Path(out_dir) / options.get("output_image", "sstv_like.png"))
        if not cv2.imwrite(image_path, base):
            raise StegoError("Impossibile scrivere immagine SSTV-like.")
        return {"output_image": image_path, "width": width, "height": height}

    def decode(self, options: dict, progress: callable | None = None) -> dict:
        image = cv2.imread(options["input_image"], cv2.IMREAD_COLOR)
        if image is None:
            raise StegoError("Immagine SSTV-like non leggibile.")
        flat = image.reshape(-1, 3)
        bits = np.where(flat[:, 0] > 127, 1, 0).astype(np.uint8)
        size_prefix = np.packbits(bits[:64]).tobytes()
        expected_len = struct.unpack(">Q", size_prefix)[0]
        payload_bits = bits[64:64 + expected_len * 8]
        if len(payload_bits) < expected_len * 8:
            raise StegoError("Payload SSTV-like incompleto.")
        payload = np.packbits(payload_bits).tobytes()[:expected_len]
        return {"payload": payload, "input_image": str(Path(options["input_image"]).resolve())}

