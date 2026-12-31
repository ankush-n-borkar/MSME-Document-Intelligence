import hashlib
import secrets
import base64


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
