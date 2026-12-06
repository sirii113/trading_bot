"""Real PBKDF2 password hashing, JWT authentication, and password reset flow."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from fastapi import Depends, Header, HTTPException, status

from config.settings import get_settings
from database.db import Database, get_db, utc_now_iso

PBKDF2_ITERATIONS = 200_000


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    """Hash a password with PBKDF2-HMAC-SHA256 and a per-user random salt."""
    salt_hex = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt_hex),
        PBKDF2_ITERATIONS,
    )
    return dk.hex(), salt_hex


def verify_password(password: str, stored_hash: str, salt_hex: str) -> bool:
    """Constant-time password verification."""
    candidate, _ = hash_password(password, salt=salt_hex)
    return hmac.compare_digest(candidate, stored_hash)


def create_access_token(user: dict[str, Any]) -> str:
    """Issue a signed JWT access token."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user["id"]),
        "email": user["email"],
        "full_name": user["full_name"],
        "role": user.get("role", "trader"),
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token."""
    settings = get_settings()
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        ) from exc


class AuthService:
    """Handles user registration, sign-in, and password reset."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def register(self, email: str, full_name: str, password: str) -> dict[str, Any]:
        clean_email = email.strip().lower()
        existing = self.db.fetch_one("SELECT id FROM users WHERE email = ?", (clean_email,))
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )
        pw_hash, salt = hash_password(password)
        user_id = self.db.execute(
            """
            INSERT INTO users (email, full_name, password_hash, password_salt, role, created_at)
            VALUES (?, ?, ?, ?, 'trader', ?)
            """,
            (clean_email, full_name.strip(), pw_hash, salt, utc_now_iso()),
        )
        user = self.db.fetch_one(
            "SELECT id, email, full_name, role, created_at FROM users WHERE id = ?",
            (user_id,),
        )
        assert user is not None
        token = create_access_token(user)
        return {"access_token": token, "token_type": "bearer", "user": user}

    def login(self, email: str, password: str) -> dict[str, Any]:
        clean_email = email.strip().lower()
        user = self.db.fetch_one("SELECT * FROM users WHERE email = ?", (clean_email,))
        if not user or not verify_password(password, user["password_hash"], user["password_salt"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )
        safe_user = {
            "id": user["id"],
            "email": user["email"],
            "full_name": user["full_name"],
            "role": user["role"],
            "created_at": user["created_at"],
        }
        token = create_access_token(safe_user)
        return {"access_token": token, "token_type": "bearer", "user": safe_user}

    def request_password_reset(self, email: str) -> dict[str, Any]:
        clean_email = email.strip().lower()
        user = self.db.fetch_one("SELECT id FROM users WHERE email = ?", (clean_email,))
        if not user:
            # Generic response to prevent email enumeration
            return {
                "message": "If an account exists for that email, a reset token has been generated.",
                "reset_token": None,
            }
        raw_token = secrets.token_urlsafe(24)
        token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        expires = (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat()
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE users SET reset_token_hash = ?, reset_token_expires = ? WHERE id = ?",
                (token_hash, expires, user["id"]),
            )
        return {
            "message": "Password reset token generated (valid for 30 minutes).",
            "reset_token": raw_token,
        }

    def reset_password(self, email: str, reset_token: str, new_password: str) -> dict[str, str]:
        clean_email = email.strip().lower()
        user = self.db.fetch_one("SELECT * FROM users WHERE email = ?", (clean_email,))
        if not user or not user.get("reset_token_hash"):
            raise HTTPException(status_code=400, detail="Invalid or expired reset token.")

        token_hash = hashlib.sha256(reset_token.strip().encode("utf-8")).hexdigest()
        if not hmac.compare_digest(token_hash, user["reset_token_hash"]):
            raise HTTPException(status_code=400, detail="Invalid or expired reset token.")

        exp = datetime.fromisoformat(user["reset_token_expires"])
        if datetime.now(timezone.utc) > exp:
            raise HTTPException(status_code=400, detail="Reset token has expired.")

        pw_hash, salt = hash_password(new_password)
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE users SET password_hash = ?, password_salt = ?,
                reset_token_hash = NULL, reset_token_expires = NULL
                WHERE id = ?
                """,
                (pw_hash, salt, user["id"]),
            )
        return {"message": "Password updated successfully. You can now sign in."}


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    """FastAPI dependency that authenticates Bearer JWT requests."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Bearer authorization header.",
        )
    token = authorization.split(" ", 1)[1].strip()
    payload = decode_access_token(token)
    user = db.fetch_one(
        "SELECT id, email, full_name, role, created_at FROM users WHERE id = ?",
        (int(payload["sub"]),),
    )
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found.")
    return user
