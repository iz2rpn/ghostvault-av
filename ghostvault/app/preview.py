from __future__ import annotations

from pathlib import Path
import statistics
import wave

import cv2
import numpy as np

from ghostvault.carriers.audio import probe_wav
from ghostvault.carriers.images import iter_image_sequence, list_image_sequence, probe_image_sequence
from ghostvault.carriers.video import extract_video_info, open_video_capture
from ghostvault.core.common import StegoError


def analyze_video(path: str) -> dict:
    info = extract_video_info(path)
    cap = open_video_capture(path)
    frame = None
    try:
        ok, frame = cap.read()
        if not ok:
            raise StegoError("Video senza frame validi.")
    finally:
        cap.release()
    return {
        **info,
        "mean_bgr": [float(v) for v in frame.mean(axis=(0, 1))],
        "std_bgr": [float(v) for v in frame.std(axis=(0, 1))],
    }


def analyze_audio(path: str) -> dict:
    meta = probe_wav(path)
    peak = 0
    abs_sum = 0.0
    sq_sum = 0.0
    total = 0
    with wave.open(path, "rb") as wav_file:
        while True:
            raw = wav_file.readframes(8192)
            if not raw:
                break
            samples = np.frombuffer(raw, dtype="<i2").astype(np.int32)
            abs_samples = np.abs(samples)
            peak = max(peak, int(abs_samples.max(initial=0)))
            abs_sum += float(abs_samples.sum())
            sq_sum += float((samples.astype(np.float64) ** 2).sum())
            total += len(samples)
    return {
        **meta,
        "peak": peak,
        "mean_abs": (abs_sum / total) if total else 0.0,
        "rms": float(np.sqrt(sq_sum / total)) if total else 0.0,
    }


def analyze_images(directory: str) -> dict:
    meta = probe_image_sequence(directory)
    means = []
    for idx, (_path, frame) in enumerate(iter_image_sequence(directory)):
        means.append(float(frame.mean()))
        if idx >= 9:
            break
    return {**meta, "mean_luma_preview": statistics.mean(means) if means else 0.0}


def make_preview_image(input_path: str, output_path: str, source_type: str) -> str:
    if source_type == "video":
        cap = open_video_capture(input_path)
        try:
            ok, frame = cap.read()
            if not ok:
                raise StegoError("Video senza frame validi.")
        finally:
            cap.release()
    elif source_type == "images":
        files = list_image_sequence(input_path)
        frame = cv2.imread(str(files[0]), cv2.IMREAD_COLOR)
        if frame is None:
            raise StegoError(f"Immagine non leggibile: {files[0]}")
    else:
        raise ValueError("Preview disponibile solo per video e immagini.")

    cv2.imwrite(output_path, frame)
    return str(Path(output_path).resolve())

