from __future__ import annotations

import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from ghostvault.core.common import CryptoBundle, PBKDF2_ITERATIONS, ValidationError


def derive_key(password: str, salt: bytes, iterations: int = PBKDF2_ITERATIONS) -> bytes:
    kdf = PBKDF2HMAC(algorithm=SHA256(), length=32, salt=salt, iterations=iterations)
    return kdf.derive(password.encode("utf-8"))


def encrypt_bytes(data: bytes, password: str) -> CryptoBundle:
    salt = os.urandom(16)
    nonce = os.urandom(12)
    key = derive_key(password, salt)
    ciphertext = AESGCM(key).encrypt(nonce, data, None)
    return CryptoBundle(salt=salt, nonce=nonce, ciphertext=ciphertext)


def decrypt_bytes(bundle: CryptoBundle, password: str) -> bytes:
    key = derive_key(password, bundle.salt)
    try:
        return AESGCM(key).decrypt(bundle.nonce, bundle.ciphertext, None)
    except Exception as exc:  # pragma: no cover - cryptography raises varying exceptions
        raise ValidationError("Password errata o dati cifrati corrotti.") from exc

