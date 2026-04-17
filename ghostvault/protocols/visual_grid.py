from __future__ import annotations

from pathlib import Path
import struct

import cv2
import numpy as np

from ghostvault.core.capacity import estimate_visual_grid_capacity
from ghostvault.carriers.video import open_video_capture, probe_video
from ghostvault.core.common import CapacityError, StegoError, ensure_dir
from ghostvault.protocols.base import ProtocolBase
from ghostvault.core.stego_bits import BitCollector


class VisualGridProtocol(ProtocolBase):
    name = "visual_grid"
    carrier_kind = "visual"

    def estimate_capacity(self, options: dict) -> object:
        frame_count = int(options.get("frame_count", 32))
        grid_cols = int(options.get("grid_cols", 64))
        grid_rows = int(options.get("grid_rows", 64))
        return estimate_visual_grid_capacity(frame_count, grid_cols, grid_rows)

    def encode(self, payload: bytes, options: dict, progress: callable | None = None) -> dict:
        frame_count = int(options.get("frame_count", 32))
        grid_cols = int(options.get("grid_cols", 64))
        grid_rows = int(options.get("grid_rows", 64))
        cell_size = int(options.get("cell_size", 8))
        packet = struct.pack(">Q", len(payload)) + payload
        bits = np.unpackbits(np.frombuffer(packet, dtype=np.uint8))
        report = estimate_visual_grid_capacity(frame_count, grid_cols, grid_rows)
        if len(bits) > report.raw_capacity_bytes * 8:
            raise CapacityError("Capacita visual grid insufficiente.")

        output_dir = ensure_dir(options.get("output_dir", "visual_grid_output"))
        video_path = str(output_dir / options.get("output_video", "visual_grid.avi"))
        width = grid_cols * cell_size
        height = grid_rows * cell_size
        writer = cv2.VideoWriter(
            video_path,
            cv2.VideoWriter_fourcc(*options.get("fourcc", "FFV1")),
            float(options.get("fps", 8)),
            (width, height),
        )
        if not writer.isOpened():
            raise StegoError(f"Impossibile creare il video visual grid: {video_path}")

        cursor = 0
        try:
            for idx in range(frame_count):
                canvas = np.zeros((height, width, 3), dtype=np.uint8)
                for row in range(grid_rows):
                    for col in range(grid_cols):
                        bit = 0
                        if cursor < len(bits):
                            bit = int(bits[cursor])
                            cursor += 1
                        color = 250 if bit else 15
                        canvas[row * cell_size:(row + 1) * cell_size, col * cell_size:(col + 1) * cell_size] = color
                cv2.putText(canvas, f"VG {idx:03d}", (12, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (90, 180, 240), 1, cv2.LINE_AA)
                writer.write(canvas)
                cv2.imwrite(str(Path(output_dir) / f"grid_{idx:04d}.png"), canvas)
                if progress:
                    progress((idx + 1) / frame_count * 100.0, f"Creazione grid frame {idx + 1}/{frame_count}")
        finally:
            writer.release()

        return {"output_video": video_path, "output_dir": str(output_dir), "frame_count": frame_count}

    def decode(self, options: dict, progress: callable | None = None) -> dict:
        meta = probe_video(options["input_video"])
        cap = open_video_capture(options["input_video"])
        grid_cols = int(options.get("grid_cols", 64))
        grid_rows = int(options.get("grid_rows", 64))
        cell_size = int(options.get("cell_size", 8))
        collector = BitCollector()
        size_bytes = bytearray()
        payload = bytearray()
        expected_len: int | None = None
        frame_idx = 0
        try:
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                for row in range(grid_rows):
                    for col in range(grid_cols):
                        cell = frame[row * cell_size:(row + 1) * cell_size, col * cell_size:(col + 1) * cell_size]
                        bit = 1 if int(cell.mean()) > 127 else 0
                        packed = collector.push_bit(bit)
                        if not packed:
                            continue
                        if expected_len is None:
                            size_bytes.extend(packed)
                            if len(size_bytes) == 8:
                                expected_len = struct.unpack(">Q", bytes(size_bytes))[0]
                                if expected_len == 0:
                                    return {"payload": b"", "frame_count": meta["frame_count"]}
                        elif len(payload) < expected_len:
                            payload.extend(packed)
                            if len(payload) >= expected_len:
                                return {"payload": bytes(payload[:expected_len]), "frame_count": meta["frame_count"]}
                frame_idx += 1
                if progress:
                    progress(frame_idx / max(1, meta["frame_count"]) * 100.0, f"Analisi grid frame {frame_idx}/{meta['frame_count']}")
        finally:
            cap.release()

        if expected_len is None:
            raise StegoError("Payload visual grid insufficiente.")
        if len(payload) < expected_len:
            raise StegoError("Payload visual grid incompleto.")
        return {"payload": bytes(payload[:expected_len]), "frame_count": meta["frame_count"]}

