# GhostVault AV

GhostVault AV is a local/offline steganography suite built with Python 3.11+.
It provides a desktop GUI (CustomTkinter) and a CLI to encode and decode encrypted payloads inside video, audio, image sequences, and visual debug carriers.

## Highlights

- End-to-end secure pipeline:
  - metadata serialization
  - compression (`zlib` default, `lzma` optional)
  - authenticated encryption (AES-256-GCM)
  - block framing with CRC32
  - protocol-specific embedding
- Multi-carrier support:
  - AVI video (`lsb_video`)
  - WAV PCM 16-bit audio (`lsb_audio`)
  - image sequence directories (`image_sequence`)
  - hybrid audio+video bundles (`hybrid_av`)
  - visual carriers for diagnostics (`visual_grid`, `sstv_like`)
- Modern desktop app with tabs for Encode/Decode, analysis, logs, and progress.
- CLI support for encode/decode/analyze workflows.
- Streaming/chunked processing to keep memory usage under control on large media files.

## Project Layout

```text
ghostvault/
  app/
    gui.py
    encoder.py
    decoder.py
    preview.py
    defaults.py
    workers.py
  core/
    common.py
    crypto_utils.py
    protocol.py
    capacity.py
    stego_bits.py
  carriers/
    video.py
    audio.py
    images.py
  protocols/
    base.py
    lsb_video.py
    lsb_audio.py
    image_sequence.py
    hybrid_av.py
    visual_grid.py
    sstv_like.py
main.py
tests/test_roundtrip.py
requirements.txt
```

## Why This Structure

- `ghostvault/core`: pure domain logic and shared protocol primitives.
- `ghostvault/carriers`: media I/O and probing utilities.
- `ghostvault/protocols`: pluggable transport/embedding strategies.
- `ghostvault/app`: orchestration, UI, workers, and app defaults.

This separation keeps the project easier to maintain, test, and extend.

## Security Model

- Key derivation: PBKDF2-HMAC-SHA256 with random salt.
- Encryption: AES-256-GCM with random nonce and authentication tag verification.
- Integrity:
  - per-block CRC32 in framed stream
  - final SHA-256 validation against original payload.
- Decode fails explicitly on wrong password or corrupted data.

## Supported Protocols

- `lsb_video`: LSB embedding in AVI frames.
- `lsb_audio`: LSB embedding in 16-bit PCM WAV samples.
- `image_sequence`: LSB embedding in PNG/BMP/TIFF frame directories.
- `hybrid_av`: split/redundancy payload strategy over video+audio.
- `visual_grid`: visible black/white grid transport for debug/lab usage.
- `sstv_like`: local didactic visual mode inspired by SSTV workflows.

## Installation

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run

GUI:

```bash
python main.py
```

CLI encode:

```bash
python main.py encode --protocol lsb_video --password "secret" --text "hello" --options options_video.json
```

CLI decode:

```bash
python main.py decode --protocol lsb_video --password "secret" --options decode_video.json --output-dir decoded
```

CLI analyze:

```bash
python main.py analyze --type video --input encoded_video.avi
```

## Example Options

`options_video.json`

```json
{
  "procedural": true,
  "carrier_temp": "carrier_source.avi",
  "output_video": "encoded_video.avi",
  "width": 640,
  "height": 360,
  "fps": 24,
  "duration": 6,
  "fourcc": "FFV1",
  "lsb_count": 1,
  "compression": "zlib"
}
```

`decode_video.json`

```json
{
  "input_video": "encoded_video.avi",
  "lsb_count": 1
}
```

## Tests

Run:

```bash
python -m unittest tests/test_roundtrip.py -v
```

Covered scenarios:

- text payload roundtrip via `lsb_video`
- binary file roundtrip via `lsb_audio`
- hybrid roundtrip (`hybrid_av`)
- image-sequence roundtrip
- final SHA-256 verification

## Performance and Memory Notes

- Video, audio, and image-sequence protocols process data in streaming/chunked mode.
- Analyzer uses sampled reads instead of loading full media where possible.
- This significantly reduces RAM spikes on long carriers.

## GitHub Publication Checklist

- [x] Modular package layout (`ghostvault/*`)
- [x] English README
- [x] Automated test workflow (`.github/workflows/ci.yml`)
- [x] `.gitignore` for artifacts/cache
- [ ] Add `LICENSE` file
- [ ] Add release tags and changelog policy

## Limitations

- LSB techniques are sensitive to lossy transcoding, resizing, and heavy filtering.
- `hybrid_av` currently outputs a local bundle (`AVI + WAV + manifest`) rather than a single muxed container.
- Visual protocols are for offline/lab/debug workflows only.

## Optional Integrations

- `ffmpeg` is optional and not required for core functionality.
- Future versions can add mux/demux pipelines for richer export workflows.

## Disclaimer

Use this project only for legal, authorized, and ethical local/offline use cases.
