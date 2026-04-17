from __future__ import annotations

from pathlib import Path
import json

from ghostvault.core.common import CapacityError, ensure_dir
from ghostvault.protocols.base import ProtocolBase
from ghostvault.protocols.lsb_audio import LSBAudioProtocol
from ghostvault.protocols.lsb_video import LSBVideoProtocol


class HybridAVProtocol(ProtocolBase):
    name = "hybrid_av"
    carrier_kind = "hybrid"

    def __init__(self) -> None:
        self.video_protocol = LSBVideoProtocol()
        self.audio_protocol = LSBAudioProtocol()

    def estimate_capacity(self, options: dict) -> object:
        video = self.video_protocol.estimate_capacity(options["video"])
        audio = self.audio_protocol.estimate_capacity(options["audio"])
        return {
            "protocol": self.name,
            "video_capacity": video.usable_capacity_bytes,
            "audio_capacity": audio.usable_capacity_bytes,
            "combined_capacity": video.usable_capacity_bytes + audio.usable_capacity_bytes,
            "mode": options.get("hybrid_mode", "split"),
        }

    def encode(self, payload: bytes, options: dict, progress: callable | None = None) -> dict:
        out_dir = ensure_dir(options["output_dir"])
        hybrid_mode = options.get("hybrid_mode", "split")
        video_options = dict(options["video"])
        audio_options = dict(options["audio"])
        video_options["output_video"] = str(out_dir / video_options.get("output_name", "carrier_video.avi"))
        audio_options["output_audio"] = str(out_dir / audio_options.get("output_name", "carrier_audio.wav"))
        if hybrid_mode == "redundancy":
            video_result = self.video_protocol.encode(payload, video_options, progress)
            audio_result = self.audio_protocol.encode(payload, audio_options, progress)
            manifest = {"mode": hybrid_mode, "video": video_result["output_path"], "audio": audio_result["output_path"]}
        else:
            midpoint = len(payload) // 2
            video_part = payload[:midpoint]
            audio_part = payload[midpoint:]
            video_cap = self.video_protocol.estimate_capacity(video_options).usable_capacity_bytes
            audio_cap = self.audio_protocol.estimate_capacity(audio_options).usable_capacity_bytes
            if len(video_part) > video_cap or len(audio_part) > audio_cap:
                raise CapacityError("CapacitÃ  insufficiente per modalitÃ  hybrid split.")
            video_result = self.video_protocol.encode(video_part, video_options, progress)
            audio_result = self.audio_protocol.encode(audio_part, audio_options, progress)
            manifest = {
                "mode": hybrid_mode,
                "video": video_result["output_path"],
                "audio": audio_result["output_path"],
                "split_index": midpoint,
            }
        manifest_path = out_dir / "hybrid_bundle.json"
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return {"bundle_path": str(manifest_path), "video": video_result, "audio": audio_result}

    def decode(self, options: dict, progress: callable | None = None) -> dict:
        manifest_path = Path(options["bundle_path"])
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        video_payload = self.video_protocol.decode({"input_video": manifest["video"], **options.get("video", {})}, progress)["payload"]
        audio_payload = self.audio_protocol.decode({"input_audio": manifest["audio"], **options.get("audio", {})}, progress)["payload"]
        if manifest["mode"] == "redundancy":
            if video_payload != audio_payload:
                raise CapacityError("I due payload ridondanti non coincidono.")
            payload = video_payload
        else:
            payload = video_payload + audio_payload
        return {"payload": payload, "manifest": manifest}

