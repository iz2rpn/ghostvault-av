from __future__ import annotations

import logging
from pathlib import Path
import unittest
import uuid

import cv2
import numpy as np

from ghostvault.core.common import sha256_hex
from ghostvault.app.decoder import DecodeManager
from ghostvault.app.encoder import EncodeManager


class RoundtripTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = Path.cwd() / ".test_artifacts" / f"ghostvault_test_{uuid.uuid4().hex}"
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger(f"ghostvault-test-{id(self)}")
        self.logger.handlers.clear()
        self.logger.addHandler(logging.NullHandler())
        self.encoder = EncodeManager(self.logger)
        self.decoder = DecodeManager(self.logger)
        self.password = "correct horse battery staple"

    def _decode_assert(self, protocol: str, options: dict, password: str | None = None):
        return self.decoder.decode(protocol, password or self.password, options)

    def _make_image_sequence(self, directory: Path, count: int = 8, width: int = 320, height: int = 180) -> Path:
        directory.mkdir(parents=True, exist_ok=True)
        for index in range(count):
            frame = np.zeros((height, width, 3), dtype=np.uint8)
            frame[..., 0] = (index * 17) % 255
            frame[..., 1] = np.linspace(0, 255, width, dtype=np.uint8)
            frame[..., 2] = np.linspace(0, 255, height, dtype=np.uint8)[:, None]
            cv2.imwrite(str(directory / f"frame_{index:03d}.png"), frame)
        return directory

    def test_text_roundtrip_video_lsb(self) -> None:
        payload = self.encoder.make_payload(text="Messaggio segreto di test")
        output_path = self.temp_dir / "video_encoded.avi"
        options = {
            "procedural": True,
            "carrier_temp": str(self.temp_dir / "video_source.avi"),
            "output_video": str(output_path),
            "width": 640,
            "height": 360,
            "fps": 24,
            "duration": 6,
            "fourcc": "FFV1",
            "lsb_count": 1,
        }
        self.encoder.encode("lsb_video", payload, self.password, options)
        decoded = self._decode_assert("lsb_video", {"input_video": str(output_path), "lsb_count": 1})
        self.assertEqual(decoded.data, payload.data)
        self.assertEqual(decoded.metadata.original_sha256, sha256_hex(payload.data))

    def test_binary_file_roundtrip_audio_lsb(self) -> None:
        source = self.temp_dir / "payload.bin"
        source.write_bytes(bytes(range(64)) * 4)
        payload = self.encoder.make_payload(file_path=str(source))
        output_path = self.temp_dir / "audio_encoded.wav"
        options = {
            "procedural": True,
            "carrier_temp": str(self.temp_dir / "audio_source.wav"),
            "output_audio": str(output_path),
            "sample_rate": 44100,
            "channels": 2,
            "duration": 4,
            "lsb_count": 1,
        }
        self.encoder.encode("lsb_audio", payload, self.password, options)
        decoded = self._decode_assert("lsb_audio", {"input_audio": str(output_path), "lsb_count": 1})
        self.assertEqual(decoded.data, source.read_bytes())
        self.assertEqual(decoded.metadata.original_sha256, sha256_hex(source.read_bytes()))

    def test_hybrid_roundtrip(self) -> None:
        payload = self.encoder.make_payload(text="Hybrid payload " * 120)
        output_dir = self.temp_dir / "hybrid"
        options = {
            "output_dir": str(output_dir),
            "hybrid_mode": "split",
            "video": {
                "procedural": True,
                "carrier_temp": str(self.temp_dir / "hybrid_video_source.avi"),
                "width": 640,
                "height": 360,
                "fps": 24,
                "duration": 6,
                "fourcc": "FFV1",
                "lsb_count": 1,
                "output_name": "video.avi",
            },
            "audio": {
                "procedural": True,
                "carrier_temp": str(self.temp_dir / "hybrid_audio_source.wav"),
                "sample_rate": 44100,
                "channels": 2,
                "duration": 6,
                "lsb_count": 1,
                "output_name": "audio.wav",
            },
        }
        result = self.encoder.encode("hybrid_av", payload, self.password, options)
        decoded = self._decode_assert("hybrid_av", {"bundle_path": result["bundle_path"]})
        self.assertEqual(decoded.data, payload.data)

    def test_image_sequence_roundtrip(self) -> None:
        input_dir = self._make_image_sequence(self.temp_dir / "frames")
        payload = self.encoder.make_payload(text="Sequence payload")
        output_dir = self.temp_dir / "frames_encoded"
        options = {"input_dir": str(input_dir), "output_dir": str(output_dir), "lsb_count": 1}
        self.encoder.encode("image_sequence", payload, self.password, options)
        decoded = self._decode_assert("image_sequence", {"input_dir": str(output_dir), "lsb_count": 1})
        self.assertEqual(decoded.data, payload.data)

    def test_sha256_final_verification(self) -> None:
        payload = self.encoder.make_payload(text="Hash verification content")
        output_path = self.temp_dir / "verify_video.avi"
        options = {
            "procedural": True,
            "carrier_temp": str(self.temp_dir / "verify_source.avi"),
            "output_video": str(output_path),
            "width": 640,
            "height": 360,
            "fps": 24,
            "duration": 6,
            "fourcc": "FFV1",
            "lsb_count": 1,
        }
        self.encoder.encode("lsb_video", payload, self.password, options)
        decoded = self._decode_assert("lsb_video", {"input_video": str(output_path), "lsb_count": 1})
        self.assertEqual(decoded.metadata.original_sha256, sha256_hex(decoded.data))


if __name__ == "__main__":
    unittest.main()

