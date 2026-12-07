"""Import existing legacy DailyFit users.csv into the configured PostgreSQL DB.

Run locally with DATABASE_URL set to the Supabase PostgreSQL connection URL:
    python migrate_csv_accounts.py --csv path/to/users.csv --dry-run
    python migrate_csv_accounts.py --csv path/to/users.csv

The import preserves existing PBKDF2 salt/hash/iteration values; plaintext
passwords are never needed or written.
"""
from __future__ import annotations
import argparse
import csv
import re
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from database import User, get_session_factory, init_database
from auth_service import default_profile


def username_base(email: str) -> str:
    value = re.sub(r"[^a-z0-9_.]", "_", email.split("@", 1)[0].lower())[:20].strip("._")
    return value if len(value) >= 3 else "dailyfit_user"


def main() -> int:
    parser = argparse.ArgumentParser(description="Migrate DailyFit CSV accounts to Supabase PostgreSQL")
    parser.add_argument("--csv", default="data/users.csv", help="Path to legacy users.csv")
    parser.add_argument("--dry-run", action="store_true", help="Validate and preview without inserting")
    args = parser.parse_args()
    path = Path(args.csv).expanduser().resolve()
    if not path.exists():
        parser.error(f"CSV file not found: {path}")

    is_postgres = init_database()
    if not is_postgres:
        parser.error("DATABASE_URL is not PostgreSQL. Set it to your Supabase connection URL first.")

    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))

    factory, _ = get_session_factory()
    imported = skipped = 0
    with factory() as session:
        for row in rows:
            email = str(row.get("email", "")).strip().lower()
            user_id = str(row.get("user_id", "")).strip()
            salt = str(row.get("password_salt", "")).strip()
            password_hash = str(row.get("password_hash", "")).strip()
            try:
                if not email or not user_id or not salt or not password_hash:
                    raise ValueError("missing required account field")
                bytes.fromhex(salt); bytes.fromhex(password_hash)
                iterations = int(row.get("password_iterations") or 600_000)
                if iterations < 100_000:
                    raise ValueError("password iterations too low")
            except (ValueError, TypeError):
                skipped += 1
                print(f"SKIP invalid/incomplete account: {email or '(unknown)'}")
                continue
            if session.scalar(select(User.id).where(User.email == email)) or session.get(User, user_id):
                skipped += 1
                print(f"SKIP already imported: {email}")
                continue
            name = str(row.get("display_name") or email.split("@", 1)[0]).strip()[:60]
            base = username_base(email)
            username = base
            suffix = 1
            while session.scalar(select(User.id).where(User.username == username)):
                tail = f"_{suffix}"
                username = base[:20-len(tail)] + tail
                suffix += 1
            profile = default_profile(name, email, username)
            try:
                created = datetime.fromisoformat(row["created_at"]) if row.get("created_at") else None
            except ValueError:
                created = None
            user = User(
                id=user_id, email=email, display_name=name, username=username,
                password_salt=salt, password_hash=password_hash,
                password_iterations=iterations, profile=profile,
            )
            if created:
                user.created_at = created
            if args.dry_run:
                print(f"WOULD IMPORT: {email}")
                skipped += 0
            else:
                session.add(user)
                imported += 1
                print(f"IMPORTED: {email}")
        if args.dry_run:
            session.rollback()
        else:
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise SystemExit("Import stopped due to a duplicate or database constraint. Review the CSV and retry.")
    print(f"Finished. Imported: {imported}; skipped: {skipped}; source rows: {len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
