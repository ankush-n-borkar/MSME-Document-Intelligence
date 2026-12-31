import pytest
from io import BytesIO
from fastapi import UploadFile, HTTPException
from app.utils.hashing import compute_sha256
from app.utils.file_storage import validate_file, sanitize_filename
from app.core.security import hash_password, verify_password


def test_sha256_hash_computation():
    data = b"INVOICE SAMPLE CONTENT"
    hash1 = compute_sha256(data)
    hash2 = compute_sha256(data)
    assert hash1 == hash2
    assert len(hash1) == 64
    assert hash1 == "4542f234cfec623dd901eab91eb00de87a912e7773eda093e2bd0ed68d964838"


def test_sanitize_filename():
    assert sanitize_filename("../../../etc/passwd") == "passwd"
    assert sanitize_filename("..\\..\\Windows\\System32\\cmd.exe") == "cmd.exe"
    assert sanitize_filename("normal_invoice.pdf") == "normal_invoice.pdf"


def test_validate_file_valid_pdf():
    file = UploadFile(filename="invoice.pdf", file=BytesIO(b"%PDF-1.4 test content"))
    ext = validate_file(file, b"%PDF-1.4 test content")
    assert ext == "pdf"


def test_validate_file_rejects_mismatched_content_signature():
    file = UploadFile(filename="invoice.png", file=BytesIO(b"not an image"))
    with pytest.raises(HTTPException) as exc_info:
        validate_file(file, b"not an image")
    assert exc_info.value.status_code == 400
    assert "does not match" in exc_info.value.detail


def test_validate_file_invalid_extension():
    file = UploadFile(filename="malicious.exe", file=BytesIO(b"executable data"))
    with pytest.raises(HTTPException) as exc_info:
        validate_file(file, b"executable data")
    assert exc_info.value.status_code == 400
    assert "not supported" in exc_info.value.detail


def test_validate_file_empty():
    file = UploadFile(filename="empty.pdf", file=BytesIO(b""))
    with pytest.raises(HTTPException) as exc_info:
        validate_file(file, b"")
    assert exc_info.value.status_code == 400
    assert "empty" in exc_info.value.detail


def test_validate_file_oversized():
    # 11MB file exceeds default 10MB limit
    oversized = b"0" * (11 * 1024 * 1024)
    file = UploadFile(filename="large.pdf", file=BytesIO(oversized))
    with pytest.raises(HTTPException) as exc_info:
        validate_file(file, oversized)
    assert exc_info.value.status_code == 413


def test_password_hashing_and_verification():
    plain = "Secr3tP@ssw0rd!"
    hashed = hash_password(plain)
    assert verify_password(plain, hashed) is True
    assert verify_password("WrongPassword", hashed) is False
