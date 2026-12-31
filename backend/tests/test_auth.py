from datetime import datetime, timezone
from unittest.mock import patch
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.security import create_access_token, decode_access_token, hash_password
from app.main import app


client = TestClient(app)


def test_jwt_create_and_verify_roundtrip():
    token, _ = create_access_token({"sub": "1", "email": "admin@test.com", "role": "admin"}, settings.JWT_SECRET_KEY, 60)
    claims = decode_access_token(token, settings.JWT_SECRET_KEY)
    assert claims["sub"] == "1"
    assert claims["role"] == "admin"

    try:
        decode_access_token(token + "tamper", settings.JWT_SECRET_KEY)
        assert False, "Expected ValueError on tampered token"
    except ValueError:
        pass


def test_protected_endpoints_reject_unauthenticated_requests():
    for path in [
        "/api/v1/auth/me",
        "/api/v1/businesses",
        "/api/v1/users",
        "/api/v1/documents",
        "/api/v1/dashboard/statistics",
    ]:
        resp = client.get(path)
        assert resp.status_code == 401, f"Expected 401 on {path}, got {resp.status_code}"


def test_login_valid_and_invalid_credentials():
    pwd_hash = hash_password("StrongPass123!")
    fake_user = {
        "user_id": 1,
        "business_id": 1,
        "name": "Workspace Admin",
        "email": "admin@example.com",
        "role": "admin",
        "phone": None,
        "business_name": "Sharma Electronics Pvt Ltd",
        "is_active": True,
        "created_at": datetime.now(timezone.utc),
        "password_hash": pwd_hash,
        "permissions": ["users:manage"],
    }
    with (
        patch("app.api.v1.endpoints.auth.UserRepository.get_user_by_email", return_value=fake_user),
        patch("app.api.v1.endpoints.auth.UserRepository.record_login"),
    ):
        bad = client.post("/api/v1/auth/login", json={"email": "admin@example.com", "password": "wrong"})
        assert bad.status_code == 401

        ok = client.post("/api/v1/auth/login", json={"email": "admin@example.com", "password": "StrongPass123!"})
        assert ok.status_code == 200
        body = ok.json()
        assert body["access_token"]
        assert body["user"]["email"] == "admin@example.com"
        assert "password_hash" not in body["user"]


def test_rbac_blocks_unauthorized_roles_and_allows_admin():
    staff_token, _ = create_access_token({"sub": "2", "role": "staff"}, settings.JWT_SECRET_KEY, 60)
    reviewer_token, _ = create_access_token({"sub": "3", "role": "reviewer"}, settings.JWT_SECRET_KEY, 60)
    admin_token, _ = create_access_token({"sub": "1", "role": "admin"}, settings.JWT_SECRET_KEY, 60)

    def fake_get_user(user_id: int, include_password_hash: bool = False):
        roles = {1: "admin", 2: "staff", 3: "reviewer"}
        return {
            "user_id": user_id,
            "business_id": 1,
            "name": f"User {user_id}",
            "email": f"u{user_id}@example.com",
            "role": roles[user_id],
            "business_name": "Test Biz",
            "is_active": True,
            "permissions": [],
        }

    with (
        patch("app.api.deps.UserRepository.get_user_by_id", side_effect=fake_get_user),
        patch("app.api.deps.MongoUserAuthRepository.is_token_revoked", return_value=False),
    ):
        # Staff cannot create users, delete documents, or create businesses
        assert client.post(
            "/api/v1/users",
            headers={"Authorization": f"Bearer {staff_token}"},
            json={"business_id": 1, "name": "New", "email": "n@e.com", "password": "Password123", "role": "staff"},
        ).status_code == 403
        assert client.delete(
            "/api/v1/documents/1",
            headers={"Authorization": f"Bearer {staff_token}"},
        ).status_code == 403
        assert client.post(
            "/api/v1/businesses",
            headers={"Authorization": f"Bearer {staff_token}"},
            json={"business_name": "X", "industry_type": "IT", "city": "B", "state": "KA", "pin_code": "560001"},
        ).status_code == 403

        # Reviewer cannot archive documents
        assert client.post(
            "/api/v1/documents/1/archive",
            headers={"Authorization": f"Bearer {reviewer_token}"},
        ).status_code == 403

        # Admin can access /auth/me
        me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {admin_token}"})
        assert me.status_code == 200
        assert me.json()["role"] == "admin"


def test_logout_revokes_token():
    token, _ = create_access_token({"sub": "1", "role": "admin"}, settings.JWT_SECRET_KEY, 60)
    revoked_jtis: set[str] = set()

    def fake_revoke(jti: str, exp: int):
        revoked_jtis.add(jti)

    def fake_is_revoked(jti: str):
        return jti in revoked_jtis

    admin_user = {
        "user_id": 1,
        "business_id": 1,
        "name": "Admin",
        "email": "admin@example.com",
        "role": "admin",
        "business_name": "Test Biz",
        "is_active": True,
        "permissions": ["users:manage"],
    }

    with (
        patch("app.api.deps.UserRepository.get_user_by_id", return_value=admin_user),
        patch("app.api.deps.MongoUserAuthRepository.is_token_revoked", side_effect=fake_is_revoked),
        patch("app.api.v1.endpoints.auth.MongoUserAuthRepository.revoke_token", side_effect=fake_revoke),
    ):
        out = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {token}"})
        assert out.status_code == 200
        after = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert after.status_code == 401
