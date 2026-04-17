"""Capacity estimators used before embedding payloads into carriers."""

from __future__ import annotations

from ghostvault.core.common import CapacityReport


def bits_to_bytes(bits: int) -> int:
    """Convert a bit count to full bytes."""
    return bits // 8


def estimate_video_capacity(
    frame_count: int,
    width: int,
    height: int,
    channels: int = 3,
    lsb_count: int = 1,
    overhead_bytes: int = 512,
) -> CapacityReport:
    """Estimate raw/usable byte capacity for LSB video embedding."""
    raw_bits = frame_count * width * height * channels * lsb_count
    raw_bytes = bits_to_bytes(raw_bits)
    return CapacityReport(
        protocol="lsb_video",
        carrier_kind="video",
        raw_capacity_bytes=raw_bytes,
        overhead_bytes=overhead_bytes,
        usable_capacity_bytes=max(0, raw_bytes - overhead_bytes),
        details={"frame_count": frame_count, "width": width, "height": height, "channels": channels, "lsb_count": lsb_count},
    )


def estimate_audio_capacity(sample_count: int, channels: int = 1, lsb_count: int = 1, overhead_bytes: int = 512) -> CapacityReport:
    """Estimate raw/usable byte capacity for LSB audio embedding."""
    raw_bits = sample_count * channels * lsb_count
    raw_bytes = bits_to_bytes(raw_bits)
    return CapacityReport(
        protocol="lsb_audio",
        carrier_kind="audio",
        raw_capacity_bytes=raw_bytes,
        overhead_bytes=overhead_bytes,
        usable_capacity_bytes=max(0, raw_bytes - overhead_bytes),
        details={"sample_count": sample_count, "channels": channels, "lsb_count": lsb_count},
    )


def estimate_image_sequence_capacity(
    image_count: int,
    width: int,
    height: int,
    channels: int = 3,
    lsb_count: int = 1,
    overhead_bytes: int = 512,
) -> CapacityReport:
    """Estimate capacity for image sequence embedding using video-equivalent math."""
    return estimate_video_capacity(image_count, width, height, channels, lsb_count, overhead_bytes)


def estimate_visual_grid_capacity(frame_count: int, grid_cols: int, grid_rows: int, overhead_bytes: int = 512) -> CapacityReport:
    """Estimate capacity for visible grid carriers where each cell stores one bit."""
    raw_bits = frame_count * grid_cols * grid_rows
    raw_bytes = bits_to_bytes(raw_bits)
    return CapacityReport(
        protocol="visual_grid",
        carrier_kind="visual",
        raw_capacity_bytes=raw_bytes,
        overhead_bytes=overhead_bytes,
        usable_capacity_bytes=max(0, raw_bytes - overhead_bytes),
        details={"frame_count": frame_count, "grid_cols": grid_cols, "grid_rows": grid_rows},
    )

