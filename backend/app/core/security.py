import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import secrets
from typing import Any


VALID_ROLES = ("admin", "manager", "reviewer", "staff")

ROLE_PERMISSIONS: dict[str, list[str]] = {
    "admin": [
        "documents:read",
        "documents:upload",
        "documents:reprocess",
        "documents:archive",
        "documents:delete",
        "extractions:review",
        "businesses:manage",
        "users:manage",
        "analytics:view",
    ],
    "manager": [
        "documents:read",
        "documents:upload",
        "documents:reprocess",
        "documents:archive",
        "documents:delete",
        "extractions:review",
        "businesses:manage",
        "analytics:view",
    ],
    "reviewer": [
        "documents:read",
        "documents:reprocess",
        "extractions:review",
        "analytics:view",
    ],
    "staff": [
        "documents:read",
        "documents:upload",
    ],
}


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def create_access_token(
    payload: dict[str, Any],
    secret_key: str,
    expires_minutes: int = 480,
) -> tuple[str, datetime]:
    """Create an HS256 JWT signed with HMAC-SHA256."""
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=expires_minutes)
    header = {"alg": "HS256", "typ": "JWT"}
    claims = {
        **payload,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "jti": secrets.token_hex(12),
    }
    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    claims_b64 = _b64url_encode(json.dumps(claims, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{claims_b64}".encode("ascii")
    sig = hmac.new(secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_b64}.{claims_b64}.{_b64url_encode(sig)}", exp


def decode_access_token(token: str, secret_key: str) -> dict[str, Any]:
    """Verify HS256 JWT signature and expiration; raise ValueError on invalid/expired token."""
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Malformed authentication token")
    header_b64, claims_b64, sig_b64 = parts
    signing_input = f"{header_b64}.{claims_b64}".encode("ascii")
    expected_sig = hmac.new(secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    try:
        provided_sig = _b64url_decode(sig_b64)
    except Exception as exc:
        raise ValueError("Invalid token signature encoding") from exc
    if not hmac.compare_digest(expected_sig, provided_sig):
        raise ValueError("Invalid token signature")
    try:
        claims = json.loads(_b64url_decode(claims_b64).decode("utf-8"))
    except Exception as exc:
        raise ValueError("Invalid token payload") from exc
    exp = claims.get("exp")
    if not isinstance(exp, int) or datetime.now(timezone.utc).timestamp() >= exp:
        raise ValueError("Session expired. Please sign in again.")
    return claims


def generate_secure_token(length: int = 32) -> str:
    """Generate cryptographically secure random token."""
    return secrets.token_hex(length)


def hash_password(password: str) -> str:
    """Hash passwords with the memory-hard scrypt key derivation function."""
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    return "scrypt$" + base64.urlsafe_b64encode(salt).decode() + "$" + base64.urlsafe_b64encode(derived).decode()


def verify_password(plain_password: str, stored_hash: str) -> bool:
    """Verify a scrypt password hash; retain compatibility with old salted hashes."""
    if stored_hash.startswith("scrypt$"):
        try:
            _, salt_value, hash_value = stored_hash.split("$", 2)
            salt = base64.urlsafe_b64decode(salt_value.encode())
            expected = base64.urlsafe_b64decode(hash_value.encode())
            actual = hashlib.scrypt(
                plain_password.encode("utf-8"),
                salt=salt,
                n=2**14,
                r=8,
                p=1,
                dklen=len(expected),
            )
            return secrets.compare_digest(actual, expected)
        except (ValueError, TypeError):
            return False
    if "$" not in stored_hash:
        return False
    salt, hashed = stored_hash.split("$", 1)
    test_hash = hashlib.sha256((salt + plain_password).encode("utf-8")).hexdigest()
    return secrets.compare_digest(hashed, test_hash)
