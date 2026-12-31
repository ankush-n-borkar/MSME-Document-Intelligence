import hashlib


def compute_sha256(content: bytes) -> str:
    """Compute SHA-256 hexadecimal digest for exact-file duplicate detection."""
    hasher = hashlib.sha256()
    hasher.update(content)
    return hasher.hexdigest()
