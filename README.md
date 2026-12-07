# DailyFit — Streamlit + Supabase edition

A Streamlit-native conversion of DailyFit. It keeps the navy / glacier-blue / electric-lime visual identity, split-screen email/password login, dashboard quote panel, 9:15 Shorts frame, Trainer section, and settings destinations for Account and Support Centre.

This is a separate Streamlit project. It does **not** overwrite the existing Flask project. Keep the Flask project as a backup until this version has been tested.

## Features in this Streamlit edition

- Email/password registration and login (PBKDF2-HMAC-SHA256 with a unique salt per account)
- PostgreSQL persistence through Supabase; local SQLite fallback for development
- Classic DailyFit dashboard with greeting, one wide Today workout card, three large Scheduled Workouts / Diet / Progress tiles, and 15 rotating motivation quotes on the right after login
- Weekly workout schedule, exercise list, live session timer with pause/resume, rest timer, set checklist, quick logging, and history
- Sample dining menu, custom meal logging, meal-photo logging with user-confirmed calorie estimates, and daily calorie totals
- Progress streaks, total sessions, sets, and training time
- Member search, friend requests, and invite-code challenges
- Shorts upload or video URL, portrait 9:15 presentation, likes, report flow, and delete-own-post
- Trainer / gym-buddy requests and accept flow
- Account settings, profile updates, password changes, account deletion, and Support Centre
- Per-user ownership for private records; public feed/request views intentionally expose only their relevant fields

## Important differences from the Flask website

Streamlit is a different UI framework. The layout has been rebuilt using Streamlit components and CSS, so the exact browser DOM, animation behavior, and pixel-perfect positioning of the original HTML/JavaScript interface cannot be retained. The DailyFit branding, palette, content hierarchy, requested navigation, motivation panel, and feature flow have been retained as closely as Streamlit allows.

Meal-photo logging stores the uploaded photo and the user-confirmed food name/calorie estimate; automatic AI food recognition is not part of this free build. The free prototype uses a database-backed email/password system. Streamlit's browser session is used for the active login session; the app does not implement a custom long-lived remember-me cookie. Password reset email and email verification are not implemented in this prototype. Add these, abuse controls, a privacy policy, and moderation before a broad public launch.

Short videos are stored as PostgreSQL binary data with an 5 MB per-video limit in this free prototype. For larger usage, move video bytes to object storage and keep only a URL/metadata in PostgreSQL.

## 1. Run locally

Use Python 3.11 or 3.12 (Streamlit Community Cloud's default runtime is currently Python 3.12).

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py
```

If you have Python 3.13 and want to use it locally, this app should also work with it:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py
```

Without `DATABASE_URL`, local development uses `dailyfit_streamlit.db` in this folder. Do not use that local SQLite file as the database for Streamlit Community Cloud; the cloud filesystem is not a permanent database. Run the included storage/auth tests with `python -m pip install -r requirements-dev.txt` and `python -m pytest -q`.

## 2. Create a free Supabase database

1. Create a project at https://supabase.com/dashboard.
2. Pick the Free plan.
3. Select the closest practical region available to your users (for users in India, choose an India region if offered; otherwise compare nearby Asian regions).
4. Set a strong database password and store it in a password manager.
5. Open the project's Connect dialog and copy a PostgreSQL connection URI. Use the session pooler if the direct connection is IPv6-only or unavailable from the host running Streamlit.
6. Replace the placeholders in `.streamlit/secrets.toml.example` with the real URI, then save as `.streamlit/secrets.toml` locally. Do not commit that real file.

The app automatically creates separate `dailyfit_streamlit_users` and `dailyfit_streamlit_records` tables on first run using SQLAlchemy. These names avoid collisions with your earlier Flask database schema. No manual SQL migration is required for a fresh database.

## 3. Configure Streamlit Community Cloud

1. Push this project to a GitHub repository (private is supported after granting Community Cloud access to private repositories).
2. Open https://share.streamlit.io and connect GitHub.
3. Choose the repository and branch.
4. Set the main file path to `streamlit_app.py`.
5. In Advanced settings / Secrets, paste the following with your real connection URI:

```toml
DATABASE_URL = "postgresql+psycopg://..."
```

6. Deploy. Community Cloud installs packages from `requirements.txt`.

The app uses Supabase PostgreSQL in the cloud. Never commit a real `.streamlit/secrets.toml`, `.env`, CSV account file, or database backup.

## 4. Migrate legacy CSV accounts

If you have an old `data/users.csv` from the Flask/local version and want existing accounts to retain their passwords, copy that file to a local, private location. Configure `DATABASE_URL` locally with your Supabase PostgreSQL connection URL, then run:

```powershell
.\.venv\Scripts\python.exe migrate_csv_accounts.py --csv "C:\path\to\users.csv" --dry-run
.\.venv\Scripts\python.exe migrate_csv_accounts.py --csv "C:\path\to\users.csv"
```

This imports the existing PBKDF2 salt/hash/iteration values. It does not import plaintext passwords. Do not upload the CSV to GitHub or share the connection URL.

## 5. Data and free-tier cautions

- Supabase Free database storage is limited; monitor usage, especially because uploaded Shorts are stored as binary data in this initial version.
- Supabase Free projects can pause after a week of low activity. A paused project can be restored, but the site/database may be unavailable until it is resumed.
- Free projects do not include automatic database backups. Export/back up data before relying on the application for important personal records.
- Streamlit Community Cloud hosts apps in the United States; this cannot currently be changed. The Supabase database region and app hosting region are separate, so some cross-region latency is possible for users in India.
- Free hosting is suitable for a prototype / early user test, not a service with guaranteed uptime or sensitive health records.

## Security notes

- Passwords are PBKDF2-HMAC-SHA256 hashes with a unique random salt; plaintext passwords are never stored.
- All private fitness records are queried by the signed-in Streamlit session's user ID.
- Public Shorts and open Trainer requests are intentionally visible to signed-in DailyFit members.
- Before a broad public launch, implement email verification, password reset, stronger anti-abuse/rate limiting, moderation/report handling, backups, and a privacy policy. Do not market DailyFit as a medical or clinical service.


## Classic dashboard layout restoration

This revision restores the simpler DailyFit dashboard structure: greeting, one wide Today workout card, and three navigation tiles for Scheduled Workouts, Diet, and Progress. The requested single-at-a-time motivation quote carousel remains in the right column after login. The secondary Workout radio navigation, weekly day grid, and extra Quick actions panel have been removed from the overview.
