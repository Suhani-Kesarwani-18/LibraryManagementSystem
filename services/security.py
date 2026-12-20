"""Cryptographic security utilities for password hashing and constant-time verification."""
from __future__ import annotations

import hashlib
import hmac
import secrets


def hash_password(password: str) -> str:
    """Hash a password using standard memory-hard scrypt with a cryptographically secure salt.

    Format: scrypt$<n>$<r>$<p>$<salt_hex>$<hash_hex>
    """
    if not isinstance(password, str) or not password:
        raise ValueError("Password must be a non-empty string.")

    salt = secrets.token_bytes(16)
    n, r, p = 16384, 8, 1
    key = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p)
    return f"scrypt${n}${r}${p}${salt.hex()}${key.hex()}"


def verify_password(password: str, hashed: str) -> bool:
    """Verify a plain-text password against a stored scrypt hash in constant time.

    Returns False if the format is invalid or credentials do not match.
    Never raises an exception on malformed hash data.
    """
    if not password or not hashed or not isinstance(hashed, str):
        return False

    parts = hashed.split("$")
    if len(parts) != 6 or parts[0] != "scrypt":
        return False

    try:
        n = int(parts[1])
        r = int(parts[2])
        p = int(parts[3])
        salt = bytes.fromhex(parts[4])
        expected_key = bytes.fromhex(parts[5])

        derived = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p)
        return hmac.compare_digest(derived, expected_key)
    except Exception:
        return False


def mask_identifier(ident: str) -> str:
    """Mask a username or email for privacy-preserving security audit logging.

    Examples:
        'admin' -> 'ad***n'
        'john.doe@example.com' -> 'jo***e@example.com'
        'ab' -> 'a***'
        'a' -> 'a***'
        '' -> '***'
    """
    if not ident or not isinstance(ident, str):
        return "***"
    ident = ident.strip()
    if not ident:
        return "***"

    if "@" in ident:
        local_part, sep, domain = ident.partition("@")
        if len(local_part) <= 2:
            masked_local = local_part[0] + "***" if local_part else "***"
        else:
            masked_local = local_part[:2] + "***" + local_part[-1]
        return f"{masked_local}@{domain}"

    if len(ident) <= 2:
        return ident[0] + "***"
    return ident[:2] + "***" + ident[-1]

