"""Local email/password authentication for DailyFit Streamlit."""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import uuid
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from database import User, get_session_factory, utcnow, user_to_dict

ITERATIONS = 600_000
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USERNAME_RE = re.compile(r"^[a-z0-9_.]{3,20}$")


def password_digest(password: str, salt_hex: str | None = None, iterations: int = ITERATIONS):
    salt_hex = salt_hex or secrets.token_bytes(16).hex()
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), iterations).hex()
    return salt_hex, digest, iterations


def verify_digest(password: str, salt_hex: str, expected_hash: str, iterations: int) -> bool:
    try:
        _, candidate, _ = password_digest(password, salt_hex, int(iterations))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(candidate, expected_hash)


def default_profile(name: str, email: str, username: str) -> dict:
    return {
        "name": name,
        "username": username,
        "bio": "",
        "goal": "get_fit",
        "experience": "beginner",
        "height_cm": None,
        "weight_kg": None,
        "weekly_goal": 4,
        "schedule": ["push", "pull", "rest", "legs", "upper", "rest", "full"],
        "theme": "glacier",
        "show_calories": True,
        "is_private": False,
        "can_help": True,
    }


def register_user(name: str, email: str, password: str) -> dict:
    name = str(name or "").strip()
    email = str(email or "").strip().lower()
    password = password or ""
    if not 2 <= len(name) <= 60:
        raise ValueError("Enter a name between 2 and 60 characters.")
    if len(email) > 254 or not EMAIL_RE.fullmatch(email):
        raise ValueError("Enter a valid email address.")
    if not 8 <= len(password) <= 128:
        raise ValueError("Password must contain 8–128 characters.")

    base = re.sub(r"[^a-z0-9_.]", "_", email.split("@", 1)[0])[:20].strip("._")
    if len(base) < 3:
        base = "dailyfit_user"
    factory, _ = get_session_factory()
    salt, hashed, iterations = password_digest(password)
    with factory() as session:
        if session.scalar(select(User.id).where(User.email == email)):
            raise ValueError("An account with this email already exists. Sign in instead.")
        username = base
        suffix = 1
        while session.scalar(select(User.id).where(User.username == username)):
            tail = f"_{suffix}"
            username = base[:20 - len(tail)] + tail
            suffix += 1
        user = User(
            id=uuid.uuid4().hex, email=email, display_name=name, username=username,
            password_salt=salt, password_hash=hashed, password_iterations=iterations,
            profile=default_profile(name, email, username), is_active=True,
        )
        session.add(user)
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            raise ValueError("That email or username is already registered.") from None
        return user_to_dict(user)


def authenticate_user(email: str, password: str) -> dict | None:
    email = str(email or "").strip().lower()
    factory, _ = get_session_factory()
    with factory() as session:
        user = session.scalar(select(User).where(User.email == email, User.is_active.is_(True)))
        if user is None:
            password_digest(password or "", "00112233445566778899aabbccddeeff", ITERATIONS)
            return None
        if not verify_digest(password or "", user.password_salt, user.password_hash, user.password_iterations):
            return None
        user.last_login_at = utcnow()
        session.commit()
        return user_to_dict(user)


def change_password(user_id: str, current: str, new: str) -> None:
    if not 8 <= len(new or "") <= 128:
        raise ValueError("New password must contain 8–128 characters.")
    factory, _ = get_session_factory()
    with factory() as session:
        user = session.get(User, user_id)
        if not user or not verify_digest(current or "", user.password_salt, user.password_hash, user.password_iterations):
            raise ValueError("Current password is incorrect.")
        salt, hashed, iterations = password_digest(new)
        user.password_salt, user.password_hash, user.password_iterations = salt, hashed, iterations
        user.updated_at = utcnow()
        session.commit()


def delete_user(user_id: str, password: str) -> None:
    factory, _ = get_session_factory()
    with factory() as session:
        user = session.get(User, user_id)
        if not user or not verify_digest(password or "", user.password_salt, user.password_hash, user.password_iterations):
            raise ValueError("Password is incorrect.")
        from database import Record
        session.query(Record).filter(Record.owner_id == user_id).delete(synchronize_session=False)
        # Remove references to this user from social records belonging to others.
        shared = session.scalars(select(Record).where(Record.kind.in_(["friend_request", "friendship", "trainer_request"]))).all()
        for row in shared:
            payload = dict(row.payload or {})
            if payload.get("target_id") == user_id or payload.get("helper_id") == user_id or payload.get("requester_id") == user_id:
                row.payload = {k: v for k, v in payload.items() if k not in {"target_id", "helper_id", "requester_id"}}
                if payload.get("status") in {"pending", "matched"}:
                    row.payload["status"] = "cancelled"
        session.delete(user)
        session.commit()
