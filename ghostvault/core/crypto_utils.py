"""Cryptographic helpers for key derivation and authenticated encryption."""

from __future__ import annotations

import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from ghostvault.core.common import CryptoBundle, PBKDF2_ITERATIONS, ValidationError


def derive_key(password: str, salt: bytes, iterations: int = PBKDF2_ITERATIONS) -> bytes:
    """Derive a 32-byte key from user password and random salt."""
    kdf = PBKDF2HMAC(algorithm=SHA256(), length=32, salt=salt, iterations=iterations)
    return kdf.derive(password.encode("utf-8"))


def encrypt_bytes(data: bytes, password: str) -> CryptoBundle:
    """Encrypt bytes using AES-256-GCM and return all required parameters."""
    salt = os.urandom(16)
    nonce = os.urandom(12)
    key = derive_key(password, salt)
    ciphertext = AESGCM(key).encrypt(nonce, data, None)
    return CryptoBundle(salt=salt, nonce=nonce, ciphertext=ciphertext)


def decrypt_bytes(bundle: CryptoBundle, password: str) -> bytes:
    """Decrypt bytes from a ``CryptoBundle`` and validate GCM tag."""
    key = derive_key(password, bundle.salt)
    try:
        return AESGCM(key).decrypt(bundle.nonce, bundle.ciphertext, None)
    except Exception as exc:  # pragma: no cover - cryptography raises varying exceptions
        raise ValidationError("Wrong password or corrupted encrypted data.") from exc

