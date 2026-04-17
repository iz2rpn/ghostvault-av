from __future__ import annotations

from pathlib import Path
import struct

import cv2
import numpy as np

from ghostvault.core.capacity import estimate_video_capacity
from ghostvault.carriers.video import create_procedural_video, open_video_capture, probe_video
from ghostvault.core.common import CapacityError, StegoError
from ghostvault.protocols.base import ProtocolBase
from ghostvault.core.stego_bits import BitCollector, bytes_to_bits


class LSBVideoProtocol(ProtocolBase):
    name = "lsb_video"
    carrier_kind = "video"

    def estimate_capacity(self, options: dict) -> object:
        if options.get("procedural"):
            fps = int(options.get("fps", 24))
            duration = float(options.get("duration", 5))
            frame_count = max(1, int(fps * duration))
            return estimate_video_capacity(
                frame_count,
                int(options["width"]),
                int(options["height"]),
                lsb_count=int(options.get("lsb_count", 1)),
            )
        meta = probe_video(options["input_video"])
        return estimate_video_capacity(
            meta["frame_count"],
            meta["width"],
            meta["height"],
            lsb_count=int(options.get("lsb_count", 1)),
        )

    def encode(self, payload: bytes, options: dict, progress: callable | None = None) -> dict:
        input_video = options.get("input_video")
        if options.get("procedural"):
            create_procedural_video(
                output_path=options["carrier_temp"],
                width=int(options["width"]),
                height=int(options["height"]),
                fps=int(options.get("fps", 24)),
                duration=float(options.get("duration", 5.0)),
                fourcc=options.get("fourcc", "FFV1"),
                seed=int(options.get("seed", 0)),
                complexity=float(options.get("complexity", 1.0)),
            )
            input_video = options["carrier_temp"]

        meta = probe_video(input_video)
        lsb_count = int(options.get("lsb_count", 1))
        channels = int(options.get("channels", 3))
        report = estimate_video_capacity(
            meta["frame_count"],
            meta["width"],
            meta["height"],
            channels=channels,
            lsb_count=lsb_count,
        )

        packet = struct.pack(">Q", len(payload)) + payload
        bits = bytes_to_bits(packet)
        if len(bits) > report.raw_capacity_bytes * 8:
            raise CapacityError("Insufficient video capacity for the requested payload.")

        output_path = options["output_video"]
        cap = open_video_capture(input_video)
        writer = cv2.VideoWriter(
            output_path,
            cv2.VideoWriter_fourcc(*options.get("fourcc", "FFV1")),
            meta["fps"],
            (meta["width"], meta["height"]),
        )
        if not writer.isOpened():
            cap.release()
            raise StegoError(f"Unable to create video: {output_path}")

        bit_index = 0
        frame_idx = 0
        try:
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                mutable = frame.copy()
                flat = mutable[:, :, :channels].reshape(-1)
                for channel_bit in range(lsb_count):
                    if bit_index >= len(bits):
                        break
                    take = min(len(bits) - bit_index, len(flat))
                    mask = ~(1 << channel_bit) & 0xFF
                    flat[:take] = (flat[:take] & mask) | (bits[bit_index:bit_index + take] << channel_bit)
                    bit_index += take
                writer.write(mutable)
                frame_idx += 1
                if progress:
                    progress(frame_idx / max(1, meta["frame_count"]) * 100.0, f"Embedding frame {frame_idx}/{meta['frame_count']}")
        finally:
            cap.release()
            writer.release()

        if bit_index < len(bits):
            raise CapacityError("Payload was not fully written into the video.")
        return {"output_path": output_path, "frame_count": meta["frame_count"], "fps": meta["fps"], "capacity": report}

    def decode(self, options: dict, progress: callable | None = None) -> dict:
        meta = probe_video(options["input_video"])
        lsb_count = int(options.get("lsb_count", 1))
        channels = int(options.get("channels", 3))
        cap = open_video_capture(options["input_video"])

        size_bytes = bytearray()
        payload = bytearray()
        expected_len: int | None = None
        collector = BitCollector()
        frame_idx = 0

        try:
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                flat = frame[:, :, :channels].reshape(-1)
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
                                    return {
                                        "payload": b"",
                                        "frame_count": meta["frame_count"],
                                        "fps": meta["fps"],
                                        "input_path": str(Path(options["input_video"]).resolve()),
                                    }
                        elif len(payload) < expected_len:
                            payload.extend(packed)
                            if len(payload) >= expected_len:
                                return {
                                    "payload": bytes(payload[:expected_len]),
                                    "frame_count": meta["frame_count"],
                                    "fps": meta["fps"],
                                    "input_path": str(Path(options["input_video"]).resolve()),
                                }
                frame_idx += 1
                if progress:
                    progress(frame_idx / max(1, meta["frame_count"]) * 100.0, f"Reading frame {frame_idx}/{meta['frame_count']}")
        finally:
            cap.release()

        if expected_len is None:
            raise StegoError("No extractable data found in the video.")
        if len(payload) < expected_len:
            raise StegoError("Incomplete video payload.")
        return {
            "payload": bytes(payload[:expected_len]),
            "frame_count": meta["frame_count"],
            "fps": meta["fps"],
            "input_path": str(Path(options["input_video"]).resolve()),
        }


