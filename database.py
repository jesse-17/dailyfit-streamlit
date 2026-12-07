"""Database layer for DailyFit Streamlit.

Uses Supabase PostgreSQL when DATABASE_URL is configured; otherwise SQLite is
used for local development only. All user-owned records are scoped by owner_id.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any
from uuid import uuid4

from sqlalchemy import (
    Boolean, DateTime, Integer, LargeBinary, String, Text, UniqueConstraint,
    create_engine, select, Index,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from sqlalchemy.types import JSON


class Base(DeclarativeBase):
    pass


PortableJSON = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "dailyfit_streamlit_users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(60), nullable=False)
    username: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    password_salt: Mapped[str] = mapped_column(String(64), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    password_iterations: Mapped[int] = mapped_column(Integer, nullable=False, default=600_000)
    profile: Mapped[dict[str, Any]] = mapped_column(PortableJSON, nullable=False, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Record(Base):
    __tablename__ = "dailyfit_streamlit_records"
    __table_args__ = (
        UniqueConstraint("owner_id", "kind", "record_key", name="uq_dailyfit_owner_kind_key"),
        Index("ix_dailyfit_owner_kind_created", "owner_id", "kind", "created_at"),
        Index("ix_dailyfit_kind_created", "kind", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    record_key: Mapped[str] = mapped_column(String(160), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(PortableJSON, nullable=False, default=dict)
    media_data: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    media_mimetype: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


def resolve_database_url() -> tuple[str, bool]:
    """Return (URL, is_persistent_postgres). DATABASE_URL can live in env or st.secrets."""
    raw = os.getenv("DATABASE_URL", "").strip()
    if not raw:
        try:
            import streamlit as st
            raw = str(st.secrets.get("DATABASE_URL", "")).strip()
        except Exception:
            raw = ""
    if not raw:
        path = os.getenv("DAILYFIT_SQLITE_PATH", "dailyfit_streamlit.db")
        return f"sqlite:///{path}", False
    if raw.startswith("postgres://"):
        raw = raw.replace("postgres://", "postgresql+psycopg://", 1)
    elif raw.startswith("postgresql://"):
        raw = raw.replace("postgresql://", "postgresql+psycopg://", 1)
    is_postgres = raw.startswith("postgresql+")
    return raw, is_postgres


@lru_cache(maxsize=4)
def _engine_for_url(url: str):
    if url.startswith("sqlite:"):
        return create_engine(url, connect_args={"check_same_thread": False}, pool_pre_ping=True)
    # Disabling psycopg auto-prepared statements keeps the app compatible with
    # Supabase's transaction pooler (if that connection mode is selected).
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=300,
        pool_size=3,
        max_overflow=2,
        connect_args={"prepare_threshold": None},
    )


def get_engine():
    url, is_postgres = resolve_database_url()
    return _engine_for_url(url), is_postgres


@lru_cache(maxsize=4)
def _factory_for_url(url: str):
    return sessionmaker(bind=_engine_for_url(url), expire_on_commit=False)


def get_session_factory():
    url, is_postgres = resolve_database_url()
    return _factory_for_url(url), is_postgres


def init_database() -> bool:
    engine, is_postgres = get_engine()
    Base.metadata.create_all(engine)
    return is_postgres


def user_to_dict(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "username": user.username,
        "profile": dict(user.profile or {}),
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


def get_user(user_id: str) -> dict[str, Any] | None:
    factory, _ = get_session_factory()
    with factory() as session:
        user = session.get(User, user_id)
        return user_to_dict(user) if user and user.is_active else None


def list_users(search: str = "", limit: int = 30) -> list[dict[str, Any]]:
    factory, _ = get_session_factory()
    term = f"%{search.strip().lower()}%"
    with factory() as session:
        stmt = select(User).where(User.is_active.is_(True))
        if search.strip():
            stmt = stmt.where((User.username.ilike(term)) | (User.display_name.ilike(term)))
        stmt = stmt.order_by(User.display_name.asc()).limit(limit)
        return [user_to_dict(u) for u in session.scalars(stmt).all()]


def save_user_profile(user_id: str, name: str, username: str, profile: dict[str, Any]) -> None:
    factory, _ = get_session_factory()
    with factory() as session:
        user = session.get(User, user_id)
        if not user:
            raise ValueError("Account no longer exists. Please sign in again.")
        user.display_name = name.strip()[:60]
        user.username = username.strip().lower().lstrip("@")[:20]
        user.profile = dict(profile)
        user.updated_at = utcnow()
        session.commit()


def create_record(owner_id: str, kind: str, payload: dict[str, Any], *, record_key: str | None = None,
                  media_data: bytes | None = None, media_mimetype: str | None = None) -> int:
    factory, _ = get_session_factory()
    key = record_key or uuid4().hex
    with factory() as session:
        row = Record(
            owner_id=owner_id, kind=kind, record_key=key, payload=dict(payload),
            media_data=media_data, media_mimetype=media_mimetype,
        )
        session.add(row)
        session.commit()
        return row.id


def update_record(record_id: int, payload: dict[str, Any], *, media_data: bytes | None = None,
                  media_mimetype: str | None = None) -> None:
    factory, _ = get_session_factory()
    with factory() as session:
        row = session.get(Record, int(record_id))
        if not row:
            raise ValueError("Record not found")
        row.payload = dict(payload)
        if media_data is not None:
            row.media_data = media_data
        if media_mimetype is not None:
            row.media_mimetype = media_mimetype
        row.updated_at = utcnow()
        session.commit()


def delete_record(record_id: int, owner_id: str | None = None) -> bool:
    factory, _ = get_session_factory()
    with factory() as session:
        row = session.get(Record, int(record_id))
        if not row or (owner_id is not None and row.owner_id != owner_id):
            return False
        session.delete(row)
        session.commit()
        return True


def get_record(record_id: int) -> dict[str, Any] | None:
    factory, _ = get_session_factory()
    with factory() as session:
        row = session.get(Record, int(record_id))
        if not row:
            return None
        return {
            "id": row.id, "owner_id": row.owner_id, "kind": row.kind,
            "record_key": row.record_key, "payload": dict(row.payload or {}),
            "media_data": row.media_data, "media_mimetype": row.media_mimetype,
            "created_at": row.created_at,
        }


def list_records(owner_id: str | None = None, kind: str | None = None, *, newest_first: bool = False,
                 limit: int = 100, include_media: bool = False) -> list[dict[str, Any]]:
    factory, _ = get_session_factory()
    with factory() as session:
        stmt = select(Record)
        if owner_id is not None:
            stmt = stmt.where(Record.owner_id == owner_id)
        if kind is not None:
            stmt = stmt.where(Record.kind == kind)
        stmt = stmt.order_by(Record.created_at.desc() if newest_first else Record.created_at.asc()).limit(limit)
        rows = session.scalars(stmt).all()
        return [{
            "id": r.id, "owner_id": r.owner_id, "kind": r.kind,
            "record_key": r.record_key, "payload": dict(r.payload or {}),
            "media_data": r.media_data if include_media else None,
            "media_mimetype": r.media_mimetype,
            "created_at": r.created_at,
        } for r in rows]


def count_users() -> int:
    factory, _ = get_session_factory()
    with factory() as session:
        return len(session.scalars(select(User.id)).all())
