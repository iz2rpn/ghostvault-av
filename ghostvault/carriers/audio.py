from __future__ import annotations

from pathlib import Path
import math
import wave

import numpy as np

from ghostvault.core.common import StegoError


def generate_procedural_audio(output_path: str, duration: float, sample_rate: int = 44100, channels: int = 2, volume: float = 0.35, seed: int = 0) -> str:
    total_samples = max(1, int(duration * sample_rate))
    t = np.linspace(0.0, duration, total_samples, endpoint=False)
    rng = np.random.default_rng(seed)
    freqs = [220.0, 329.63, 440.0, 554.37]
    signal = sum(np.sin(2 * math.pi * f * t + rng.random()) for f in freqs) / len(freqs)
    envelope = np.clip(np.sin(math.pi * np.linspace(0, 1, total_samples)), 0.1, 1.0)
    shaped = (signal * envelope * volume * 32767.0).astype(np.int16)
    if channels == 2:
        stereo = np.column_stack([shaped, np.roll(shaped, 127)]).reshape(-1)
    else:
        stereo = shaped
    write_wav(output_path, stereo, sample_rate, channels)
    return output_path


def read_wav(path: str) -> tuple[np.ndarray, dict]:
    with wave.open(path, "rb") as wav_file:
        channels = wav_file.getnchannels()
        sampwidth = wav_file.getsampwidth()
        framerate = wav_file.getframerate()
        frame_count = wav_file.getnframes()
        if sampwidth != 2:
            raise StegoError("Only 16-bit PCM WAV files are supported.")
        frames = wav_file.readframes(frame_count)
    samples = np.frombuffer(frames, dtype="<i2").copy()
    return samples, {
        "channels": channels,
        "sample_rate": framerate,
        "frame_count": frame_count,
        "sample_count": len(samples) // channels,
        "path": str(Path(path).resolve()),
    }


def probe_wav(path: str) -> dict:
    with wave.open(path, "rb") as wav_file:
        channels = wav_file.getnchannels()
        sampwidth = wav_file.getsampwidth()
        framerate = wav_file.getframerate()
        frame_count = wav_file.getnframes()
        if sampwidth != 2:
            raise StegoError("Only 16-bit PCM WAV files are supported.")
    return {
        "channels": channels,
        "sample_rate": framerate,
        "frame_count": frame_count,
        "sample_count": frame_count,
        "path": str(Path(path).resolve()),
    }


def write_wav(path: str, samples: np.ndarray, sample_rate: int, channels: int) -> str:
    with wave.open(path, "wb") as wav_file:
        wav_file.setnchannels(channels)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(samples.astype("<i2").tobytes())
    return path


