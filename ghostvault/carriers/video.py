from __future__ import annotations

from pathlib import Path
from typing import Iterator
import math

import cv2
import numpy as np

from ghostvault.core.common import StegoError


def open_video_capture(video_path: str) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise StegoError(f"Impossibile aprire il video: {video_path}")
    return cap


def probe_video(video_path: str) -> dict:
    cap = open_video_capture(video_path)
    try:
        return {
            "fps": cap.get(cv2.CAP_PROP_FPS) or 24.0,
            "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            "frame_count": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
        }
    finally:
        cap.release()


def generate_procedural_frame(width: int, height: int, frame_index: int, total_frames: int, seed: int = 0, complexity: float = 1.0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:height, 0:width]
    t = frame_index / max(total_frames, 1)
    gradient_r = ((x / max(width, 1)) * 255).astype(np.uint8)
    gradient_g = ((y / max(height, 1)) * 255).astype(np.uint8)
    wave = (127.5 + 127.5 * np.sin((x * 0.03 * complexity) + (t * math.tau * 2))).astype(np.uint8)
    frame = np.dstack([gradient_r, gradient_g, wave]).astype(np.uint8)
    for i in range(4):
        cx = int((0.1 + (i * 0.21) + (t * 0.3)) % 1.0 * width)
        cy = int((0.2 + (i * 0.17) + (t * 0.25)) % 1.0 * height)
        radius = int(min(width, height) * (0.05 + 0.02 * i))
        color = tuple(int(v) for v in rng.integers(50, 220, size=3))
        cv2.circle(frame, (cx, cy), radius, color, 2)
    for row in range(0, height, max(16, int(32 / max(complexity, 0.1)))):
        cv2.line(frame, (0, row), (width - 1, row), (40, 40, 40), 1)
    cv2.putText(frame, f"GhostVault {frame_index:05d}", (20, height - 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (220, 220, 220), 2, cv2.LINE_AA)
    return frame


def create_procedural_video(output_path: str, width: int, height: int, fps: int, duration: float, fourcc: str = "FFV1", seed: int = 0, complexity: float = 1.0) -> str:
    total_frames = max(1, int(duration * fps))
    writer = cv2.VideoWriter(output_path, cv2.VideoWriter_fourcc(*fourcc), fps, (width, height))
    if not writer.isOpened():
        raise StegoError(f"Codec video non supportato o output non apribile: {fourcc}")
    try:
        for frame_index in range(total_frames):
            writer.write(generate_procedural_frame(width, height, frame_index, total_frames, seed=seed, complexity=complexity))
    finally:
        writer.release()
    return output_path


def iter_video_frames(video_path: str) -> Iterator[np.ndarray]:
    cap = open_video_capture(video_path)
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            yield frame
    finally:
        cap.release()


def read_video_frames(video_path: str) -> tuple[list[np.ndarray], dict]:
    cap = open_video_capture(video_path)
    frames: list[np.ndarray] = []
    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            frames.append(frame)
    finally:
        cap.release()
    if not frames:
        raise StegoError("Il video non contiene frame.")
    return frames, {"fps": fps, "width": width, "height": height, "frame_count": len(frames)}


def write_video_frames(output_path: str, frames: list[np.ndarray], fps: float, fourcc: str = "FFV1") -> str:
    if not frames:
        raise StegoError("Nessun frame da scrivere.")
    height, width = frames[0].shape[:2]
    writer = cv2.VideoWriter(output_path, cv2.VideoWriter_fourcc(*fourcc), fps, (width, height))
    if not writer.isOpened():
        raise StegoError(f"Impossibile creare il video: {output_path}")
    try:
        for frame in frames:
            writer.write(frame)
    finally:
        writer.release()
    return output_path


def extract_video_info(video_path: str) -> dict:
    cap = open_video_capture(video_path)
    try:
        return {
            "path": str(Path(video_path).resolve()),
            "fps": cap.get(cv2.CAP_PROP_FPS) or 0.0,
            "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            "frame_count": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
            "fourcc": int(cap.get(cv2.CAP_PROP_FOURCC)),
        }
    finally:
        cap.release()

