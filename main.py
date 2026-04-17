"""CLI and GUI entrypoint for GhostVault AV."""

from __future__ import annotations

import argparse
from dataclasses import asdict, is_dataclass
import json
from pathlib import Path

from ghostvault.app.decoder import DecodeManager
from ghostvault.app.encoder import EncodeManager
from ghostvault.app.gui import run_gui
from ghostvault.app.preview import analyze_audio, analyze_images, analyze_video
from ghostvault.core.common import configure_logging


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser for encode/decode/analyze commands."""
    parser = argparse.ArgumentParser(description="GhostVault AV - local/offline stego suite")
    sub = parser.add_subparsers(dest="command")

    encode = sub.add_parser("encode", help="Encode payload into a carrier")
    encode.add_argument("--protocol", required=True)
    encode.add_argument("--password", required=True)
    encode.add_argument("--text")
    encode.add_argument("--file")
    encode.add_argument("--options", required=True, help="JSON file with protocol options")

    decode = sub.add_parser("decode", help="Decode payload from a carrier")
    decode.add_argument("--protocol", required=True)
    decode.add_argument("--password", required=True)
    decode.add_argument("--options", required=True, help="JSON file with protocol options")
    decode.add_argument("--output-dir", required=True)

    analyze = sub.add_parser("analyze", help="Analyze a carrier")
    analyze.add_argument("--type", choices=["video", "audio", "images"], required=True)
    analyze.add_argument("--input", required=True)

    sub.add_parser("gui", help="Launch desktop UI")
    return parser


def main() -> None:
    """Run GUI by default or execute the requested CLI subcommand."""
    parser = build_parser()
    args = parser.parse_args()
    if not args.command or args.command == "gui":
        run_gui()
        return

    logger = configure_logging()
    encoder = EncodeManager(logger)
    decoder = DecodeManager(logger)

    if args.command == "encode":
        options = json.loads(Path(args.options).read_text(encoding="utf-8"))
        payload = encoder.make_payload(text=args.text, file_path=args.file)
        result = encoder.encode(args.protocol, payload, args.password, options)
        print(json.dumps(result, indent=2, default=str))
    elif args.command == "decode":
        options = json.loads(Path(args.options).read_text(encoding="utf-8"))
        decoded = decoder.decode(args.protocol, args.password, options)
        output_path = decoder.write_output(decoded, args.output_dir)
        print(json.dumps({"output_path": output_path, "metadata": (asdict(decoded.metadata) if is_dataclass(decoded.metadata) else decoded.metadata)}, indent=2, default=str))
    elif args.command == "analyze":
        if args.type == "video":
            result = analyze_video(args.input)
        elif args.type == "audio":
            result = analyze_audio(args.input)
        else:
            result = analyze_images(args.input)
        print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()



