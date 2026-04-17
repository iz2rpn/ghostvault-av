"""Binary envelope and block-fragment protocol helpers."""

from __future__ import annotations

from dataclasses import asdict
import json
import lzma
import struct
import zlib

from ghostvault.core.common import (
    BLOCK_HEADER_MAGIC,
    DEFAULT_CHUNK_SIZE,
    FORMAT_MAGIC,
    FORMAT_VERSION,
    CompressionKind,
    CryptoBundle,
    DecodedPayload,
    EnvelopeMetadata,
    PayloadInput,
    ValidationError,
    sha256_hex,
)
from ghostvault.core.crypto_utils import decrypt_bytes, encrypt_bytes


def compress_bytes(data: bytes, method: CompressionKind) -> bytes:
    """Compress raw bytes with selected algorithm."""
    if method == CompressionKind.NONE:
        return data
    if method == CompressionKind.ZLIB:
        return zlib.compress(data, level=9)
    if method == CompressionKind.LZMA:
        return lzma.compress(data)
    raise ValidationError(f"Unsupported compression: {method}")


def decompress_bytes(data: bytes, method: str) -> bytes:
    """Decompress bytes using the algorithm declared in metadata."""
    compression = CompressionKind(method)
    if compression == CompressionKind.NONE:
        return data
    if compression == CompressionKind.ZLIB:
        return zlib.decompress(data)
    if compression == CompressionKind.LZMA:
        return lzma.decompress(data)
    raise ValidationError(f"Unsupported compression: {method}")


def build_envelope(
    payload: PayloadInput,
    password: str,
    compression: CompressionKind,
    protocol_name: str,
    stream_id: int,
    flags: dict | None = None,
) -> bytes:
    """Create the encrypted binary envelope with metadata and ciphertext."""
    original_sha256 = sha256_hex(payload.data)
    compressed = compress_bytes(payload.data, compression)
    bundle = encrypt_bytes(compressed, password)
    metadata = EnvelopeMetadata(
        input_kind=payload.kind.value,
        original_name=payload.name,
        original_size=len(payload.data),
        original_sha256=original_sha256,
        compression=compression.value,
        protocol_name=protocol_name,
        stream_id=stream_id,
        flags=flags or {},
    )
    meta_bytes = json.dumps(asdict(metadata), separators=(",", ":"), sort_keys=True).encode("utf-8")
    header = struct.pack(
        ">4sBBH16s12sQ",
        FORMAT_MAGIC,
        FORMAT_VERSION,
        0,
        len(meta_bytes),
        bundle.salt,
        bundle.nonce,
        len(bundle.ciphertext),
    )
    return header + meta_bytes + bundle.ciphertext


def parse_envelope(raw: bytes, password: str) -> DecodedPayload:
    """Parse, decrypt, decompress, and validate an envelope."""
    if len(raw) < struct.calcsize(">4sBBH16s12sQ"):
        raise ValidationError("Envelope too short.")
    magic, version, _reserved, meta_len, salt, nonce, cipher_len = struct.unpack(">4sBBH16s12sQ", raw[:44])
    if magic != FORMAT_MAGIC:
        raise ValidationError("Invalid magic bytes.")
    if version != FORMAT_VERSION:
        raise ValidationError(f"Unsupported protocol version: {version}")
    start = 44
    end_meta = start + meta_len
    end_cipher = end_meta + cipher_len
    if end_cipher > len(raw):
        raise ValidationError("Incomplete envelope.")
    metadata = EnvelopeMetadata(**json.loads(raw[start:end_meta].decode("utf-8")))
    plaintext = decrypt_bytes(CryptoBundle(salt=salt, nonce=nonce, ciphertext=raw[end_meta:end_cipher]), password)
    recovered = decompress_bytes(plaintext, metadata.compression)
    if sha256_hex(recovered) != metadata.original_sha256:
        raise ValidationError("Final hash mismatch.")
    return DecodedPayload(metadata=metadata, data=recovered)


def fragment_stream(payload: bytes, stream_id: int, chunk_size: int = DEFAULT_CHUNK_SIZE, redundancy: bool = False) -> bytes:
    """Split a payload into framed blocks with CRC checks."""
    total_blocks = (len(payload) + chunk_size - 1) // chunk_size or 1
    output = bytearray()
    for index in range(total_blocks):
        block = payload[index * chunk_size:(index + 1) * chunk_size]
        crc = zlib.crc32(block) & 0xFFFFFFFF
        flags = 1 if redundancy else 0
        output.extend(BLOCK_HEADER_MAGIC)
        output.extend(struct.pack(">IHHIIb", stream_id, index, total_blocks, len(block), crc, flags))
        output.extend(block)
    return bytes(output)


def defragment_stream(packet_stream: bytes) -> tuple[int, bytes]:
    """Validate and rebuild a payload from framed blocks."""
    cursor = 0
    blocks: dict[int, bytes] = {}
    stream_id = None
    expected_blocks = None
    header_size = struct.calcsize(">IHHIIb")
    while cursor < len(packet_stream):
        if cursor + 4 + header_size > len(packet_stream):
            raise ValidationError("Incomplete block stream.")
        if packet_stream[cursor:cursor + 4] != BLOCK_HEADER_MAGIC:
            raise ValidationError("Invalid block header.")
        cursor += 4
        current_stream_id, index, total_blocks, payload_len, crc, _flags = struct.unpack(
            ">IHHIIb", packet_stream[cursor:cursor + header_size]
        )
        cursor += header_size
        block = packet_stream[cursor:cursor + payload_len]
        cursor += payload_len
        if len(block) != payload_len:
            raise ValidationError("Truncated block.")
        if (zlib.crc32(block) & 0xFFFFFFFF) != crc:
            raise ValidationError(f"CRC failed on block {index}.")
        if stream_id is None:
            stream_id = current_stream_id
            expected_blocks = total_blocks
        if current_stream_id != stream_id or total_blocks != expected_blocks:
            raise ValidationError("Inconsistent block metadata.")
        blocks[index] = block
    if expected_blocks is None:
        raise ValidationError("No blocks found.")
    if len(blocks) != expected_blocks:
        raise ValidationError("Incomplete payload: missing blocks.")
    return stream_id, b"".join(blocks[i] for i in range(expected_blocks))

