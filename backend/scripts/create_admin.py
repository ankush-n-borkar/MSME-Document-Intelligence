"""
CLI utility to create or promote an initial administrator account without hardcoding passwords.
Usage:
    python backend/scripts/create_admin.py --name "Admin Name" --email "admin@company.com" --business-id 1
"""

import argparse
import getpass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.core.security import hash_password
from app.repositories.postgresql.user_repo import UserRepository


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an initial DocuMind administrator account.")
    parser.add_argument("--name", required=True, help="Full name of the administrator")
    parser.add_argument("--email", required=True, help="Administrator email address")
    parser.add_argument("--business-id", type=int, default=1, help="Associated business ID (default: 1)")
    args = parser.parse_args()

    password = getpass.getpass("Enter administrator password (min 8 chars): ")
    confirm = getpass.getpass("Confirm password: ")
    if len(password) < 8:
        print("Error: Password must be at least 8 characters.", file=sys.stderr)
        sys.exit(1)
    if password != confirm:
        print("Error: Passwords do not match.", file=sys.stderr)
        sys.exit(1)

    pwd_hash = hash_password(password)
    existing = UserRepository.get_user_by_email(args.email)
    if existing:
        UserRepository.update_password(int(existing["user_id"]), pwd_hash)
        user = UserRepository.update_user(int(existing["user_id"]), name=args.name, role="admin", is_active=True)
        print(f"Updated existing user #{user['user_id']} ({user['email']}) as admin.")
    else:
        user = UserRepository.create_user(
            business_id=args.business_id,
            name=args.name,
            email=args.email,
            password_hash=pwd_hash,
            role="admin",
        )
        print(f"Created administrator #{user['user_id']} ({user['email']}).")


if __name__ == "__main__":
    main()
