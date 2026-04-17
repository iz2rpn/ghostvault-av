from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from ghostvault.core.common import StegoError, ensure_dir


SUPPORTED_EXTENSIONS = {".png", ".bmp", ".tif", ".tiff"}


def list_image_sequence(directory: str) -> list[Path]:
    root = Path(directory)
    files = sorted([p for p in root.iterdir() if p.suffix.lower() in SUPPORTED_EXTENSIONS])
    if not files:
        raise StegoError("Nessuna immagine supportata trovata nella cartella.")
    return files


def probe_image_sequence(directory: str) -> dict:
    files = list_image_sequence(directory)
    first = cv2.imread(str(files[0]), cv2.IMREAD_COLOR)
    if first is None:
        raise StegoError(f"Immagine non leggibile: {files[0]}")
    height, width = first.shape[:2]
    return {"image_count": len(files), "width": width, "height": height, "source_dir": str(Path(directory).resolve())}


def iter_image_sequence(directory: str):
    for path in list_image_sequence(directory):
        image = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if image is None:
            raise StegoError(f"Immagine non leggibile: {path}")
        yield path, image


def read_image_sequence(directory: str) -> tuple[list[np.ndarray], dict]:
    files = list_image_sequence(directory)
    frames: list[np.ndarray] = []
    for path in files:
        image = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if image is None:
            raise StegoError(f"Immagine non leggibile: {path}")
        frames.append(image)
    return frames, probe_image_sequence(directory)


def write_image_sequence(directory: str, frames: list[np.ndarray], prefix: str = "frame") -> str:
    out_dir = ensure_dir(directory)
    for index, frame in enumerate(frames):
        path = out_dir / f"{prefix}_{index:05d}.png"
        if not cv2.imwrite(str(path), frame):
            raise StegoError(f"Impossibile scrivere l'immagine: {path}")
    return str(out_dir)

