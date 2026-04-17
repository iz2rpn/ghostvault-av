from __future__ import annotations

from pathlib import Path
from typing import Any


def build_encode_options(
    carrier_kind: str,
    output_dir: Path,
    protocol_name: str,
    input_video: str,
    input_audio: str,
    input_images: str,
    compression: str,
) -> tuple[str, dict[str, Any]]:
    options: dict[str, Any] = {"compression": compression, "chunk_size": 4096}

    if carrier_kind == "video_existing":
        options.update(
            {
                "input_video": input_video,
                "output_video": str(output_dir / "encoded_video.avi"),
                "lsb_count": 1,
                "fourcc": "FFV1",
            }
        )
    elif carrier_kind == "video_procedural":
        protocol_name = "lsb_video"
        options.update(
            {
                "procedural": True,
                "carrier_temp": str(output_dir / "carrier_source.avi"),
                "output_video": str(output_dir / "encoded_video.avi"),
                "width": 640,
                "height": 360,
                "fps": 24,
                "duration": 6,
                "fourcc": "FFV1",
                "lsb_count": 1,
            }
        )
    elif carrier_kind == "audio_existing":
        protocol_name = "lsb_audio"
        options.update(
            {
                "input_audio": input_audio,
                "output_audio": str(output_dir / "encoded_audio.wav"),
                "lsb_count": 1,
            }
        )
    elif carrier_kind == "audio_procedural":
        protocol_name = "lsb_audio"
        options.update(
            {
                "procedural": True,
                "carrier_temp": str(output_dir / "carrier_source.wav"),
                "output_audio": str(output_dir / "encoded_audio.wav"),
                "sample_rate": 44100,
                "channels": 2,
                "duration": 6,
                "lsb_count": 1,
            }
        )
    elif carrier_kind == "images":
        protocol_name = "image_sequence"
        options.update(
            {
                "input_dir": input_images,
                "output_dir": str(output_dir / "images_encoded"),
                "lsb_count": 1,
            }
        )
    elif carrier_kind == "hybrid":
        protocol_name = "hybrid_av"
        options.update(
            {
                "output_dir": str(output_dir / "hybrid_bundle"),
                "hybrid_mode": "split",
                "video": {
                    "procedural": True,
                    "carrier_temp": str(output_dir / "hybrid_source.avi"),
                    "width": 640,
                    "height": 360,
                    "fps": 24,
                    "duration": 6,
                    "fourcc": "FFV1",
                    "lsb_count": 1,
                    "output_name": "hybrid_video.avi",
                },
                "audio": {
                    "procedural": True,
                    "carrier_temp": str(output_dir / "hybrid_source.wav"),
                    "sample_rate": 44100,
                    "channels": 2,
                    "duration": 6,
                    "lsb_count": 1,
                    "output_name": "hybrid_audio.wav",
                },
            }
        )
    elif carrier_kind == "visual_grid":
        protocol_name = "visual_grid"
        options.update(
            {
                "output_dir": str(output_dir / "visual_grid"),
                "frame_count": 32,
                "grid_cols": 64,
                "grid_rows": 64,
                "cell_size": 8,
            }
        )
    elif carrier_kind == "sstv_like":
        protocol_name = "sstv_like"
        options.update({"output_dir": str(output_dir / "sstv"), "width": 512, "height": 512})
    else:
        raise ValueError("Carrier non supportato.")

    return protocol_name, options

