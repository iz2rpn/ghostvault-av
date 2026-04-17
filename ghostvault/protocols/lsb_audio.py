from __future__ import annotations

import struct
import wave

import numpy as np

from ghostvault.core.capacity import estimate_audio_capacity
from ghostvault.carriers.audio import generate_procedural_audio, probe_wav
from ghostvault.core.common import CapacityError, StegoError
from ghostvault.protocols.base import ProtocolBase
from ghostvault.core.stego_bits import BitCollector, bytes_to_bits


class LSBAudioProtocol(ProtocolBase):
    name = "lsb_audio"
    carrier_kind = "audio"

    def estimate_capacity(self, options: dict) -> object:
        if options.get("procedural"):
            sample_rate = int(options.get("sample_rate", 44100))
            duration = float(options.get("duration", 5.0))
            sample_count = max(1, int(sample_rate * duration))
            return estimate_audio_capacity(
                sample_count,
                channels=int(options.get("channels", 2)),
                lsb_count=int(options.get("lsb_count", 1)),
            )
        meta = probe_wav(options["input_audio"])
        return estimate_audio_capacity(meta["sample_count"], channels=meta["channels"], lsb_count=int(options.get("lsb_count", 1)))

    def encode(self, payload: bytes, options: dict, progress: callable | None = None) -> dict:
        input_audio = options.get("input_audio")
        if options.get("procedural"):
            generate_procedural_audio(
                output_path=options["carrier_temp"],
                duration=float(options.get("duration", 5.0)),
                sample_rate=int(options.get("sample_rate", 44100)),
                channels=int(options.get("channels", 2)),
                volume=float(options.get("volume", 0.3)),
                seed=int(options.get("seed", 0)),
            )
            input_audio = options["carrier_temp"]

        meta = probe_wav(input_audio)
        lsb_count = int(options.get("lsb_count", 1))
        report = estimate_audio_capacity(meta["sample_count"], meta["channels"], lsb_count=lsb_count)

        packet = struct.pack(">Q", len(payload)) + payload
        bits = bytes_to_bits(packet)
        if len(bits) > report.raw_capacity_bytes * 8:
            raise CapacityError("Capacita audio insufficiente.")

        bit_index = 0
        input_wave = wave.open(input_audio, "rb")
        output_wave = wave.open(options["output_audio"], "wb")
        try:
            output_wave.setparams(input_wave.getparams())
            chunk_frames = int(options.get("audio_chunk_frames", 8192))
            total_frames = input_wave.getnframes()
            processed_frames = 0

            while True:
                raw_chunk = input_wave.readframes(chunk_frames)
                if not raw_chunk:
                    break
                chunk = np.frombuffer(raw_chunk, dtype="<i2").copy()
                for channel_bit in range(lsb_count):
                    if bit_index >= len(bits):
                        break
                    take = min(len(bits) - bit_index, len(chunk))
                    mask = ~(1 << channel_bit)
                    chunk[:take] = (chunk[:take] & mask) | (bits[bit_index:bit_index + take] << channel_bit)
                    bit_index += take
                output_wave.writeframes(chunk.astype("<i2").tobytes())
                processed_frames += len(chunk) // max(1, meta["channels"])
                if progress:
                    progress(processed_frames / max(1, total_frames) * 100.0, f"Embedding audio {processed_frames}/{total_frames} frame")
        finally:
            input_wave.close()
            output_wave.close()

        if bit_index < len(bits):
            raise CapacityError("Payload non completamente scritto nell'audio.")
        return {
            "output_path": options["output_audio"],
            "sample_count": meta["sample_count"],
            "sample_rate": meta["sample_rate"],
            "channels": meta["channels"],
            "capacity": report,
        }

    def decode(self, options: dict, progress: callable | None = None) -> dict:
        meta = probe_wav(options["input_audio"])
        lsb_count = int(options.get("lsb_count", 1))
        collector = BitCollector()
        size_bytes = bytearray()
        payload = bytearray()
        expected_len: int | None = None

        wav_in = wave.open(options["input_audio"], "rb")
        try:
            chunk_frames = int(options.get("audio_chunk_frames", 8192))
            total_frames = wav_in.getnframes()
            processed_frames = 0
            while True:
                raw_chunk = wav_in.readframes(chunk_frames)
                if not raw_chunk:
                    break
                chunk = np.frombuffer(raw_chunk, dtype="<i2")
                for channel_bit in range(lsb_count):
                    bit_plane = ((chunk >> channel_bit) & 1).astype(np.uint8)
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
                                        "sample_count": meta["sample_count"],
                                        "sample_rate": meta["sample_rate"],
                                        "channels": meta["channels"],
                                    }
                        elif len(payload) < expected_len:
                            payload.extend(packed)
                            if len(payload) >= expected_len:
                                return {
                                    "payload": bytes(payload[:expected_len]),
                                    "sample_count": meta["sample_count"],
                                    "sample_rate": meta["sample_rate"],
                                    "channels": meta["channels"],
                                }
                processed_frames += len(chunk) // max(1, meta["channels"])
                if progress:
                    progress(processed_frames / max(1, total_frames) * 100.0, f"Lettura audio {processed_frames}/{total_frames} frame")
        finally:
            wav_in.close()

        if expected_len is None:
            raise StegoError("Nessun dato audio disponibile.")
        if len(payload) < expected_len:
            raise StegoError("Payload audio incompleto.")
        return {
            "payload": bytes(payload[:expected_len]),
            "sample_count": meta["sample_count"],
            "sample_rate": meta["sample_rate"],
            "channels": meta["channels"],
        }

