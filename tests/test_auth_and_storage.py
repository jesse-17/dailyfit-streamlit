from __future__ import annotations

from auth_service import authenticate_user, change_password, register_user
from database import _engine_for_url, _factory_for_url, create_record, init_database, list_records


def use_temp_db(monkeypatch, tmp_path):
    db_path = tmp_path / "test_dailyfit.sqlite3"
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DAILYFIT_SQLITE_PATH", str(db_path))
    _engine_for_url.cache_clear()
    _factory_for_url.cache_clear()
    init_database()


def test_register_login_and_change_password(monkeypatch, tmp_path):
    use_temp_db(monkeypatch, tmp_path)
    user = register_user("Test Athlete", "athlete@example.com", "StrongPass123")
    assert user["email"] == "athlete@example.com"
    assert authenticate_user("athlete@example.com", "StrongPass123")["id"] == user["id"]
    assert authenticate_user("athlete@example.com", "WrongPassword") is None
    change_password(user["id"], "StrongPass123", "AnotherPass456")
    assert authenticate_user("athlete@example.com", "AnotherPass456")["id"] == user["id"]


def test_private_records_are_scoped_to_owner(monkeypatch, tmp_path):
    use_temp_db(monkeypatch, tmp_path)
    first = register_user("First User", "first@example.com", "StrongPass123")
    second = register_user("Second User", "second@example.com", "StrongPass123")
    create_record(first["id"], "workout", {"label": "Push day"})
    create_record(second["id"], "workout", {"label": "Leg day"})
    first_rows = list_records(first["id"], "workout")
    assert len(first_rows) == 1
    assert first_rows[0]["payload"]["label"] == "Push day"
