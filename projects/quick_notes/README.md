# Quick Notes

A calm, responsive notes app for capturing everyday ideas and reminders. Notes
are stored in MongoDB, tied to a private account, and available when you sign
in from another device using the same hosted service.

Run from the repository root:

```powershell
Copy-Item projects\quick_notes\.env.example projects\quick_notes\.env
# Set QUICK_NOTES_JWT_SECRET to a random value before starting.
uv run --project projects\quick_notes quick-notes
```

Open `http://127.0.0.1:8001/`. Create an account with a username and password
(at least 8 characters), then sign in on other devices to access the same notes.
The interface adapts to desktop, tablet, and mobile screens. Notes autosave and
support search, five colors, pinning, archiving, and deletion. Dark mode is the
default; the theme toggle remembers your choice on that device.

## MongoDB

Quick Notes uses the same MongoDB environment variable names as Live Poll:
`MONGO_URI` (default `mongodb://127.0.0.1:27017`) and `MONGO_DB` (default
`live_poll`). It stores data in separate `quick_notes_users` and
`quick_notes_notes` collections, so the existing polls collection is untouched.
Quick Notes reads its own `projects\quick_notes\.env`; copy
`.env.example` there and set its Mongo URI and database name independently.
To use the same Mongo cluster/database as Live Poll, put the same values in
both apps' env files.
`MONGO_SERVER_SELECTION_TIMEOUT_MS` defaults to `5000`.

Set `QUICK_NOTES_JWT_SECRET` to a random value of at least 32 characters before
starting the app; the app refuses to start with the example value. Registration
is disabled by default. For initial setup, temporarily set
`QUICK_NOTES_REGISTRATION_ENABLED=true`, create your account over HTTPS, then
set it back to `false` and restart the service. Keep the `.env` file private.
Passwords use salted PBKDF2-HMAC-SHA256 hashes with 310,000 iterations; Task
CRUD uses the same shared password-hashing helper.
For cross-device access, use HTTPS and a MongoDB instance reachable by the
service.

## Switching to PostgreSQL later

Quick Notes currently uses MongoDB; changing only `MONGO_URI` will not switch
the application to PostgreSQL. When you are ready to migrate:

1. Add a PostgreSQL driver (for example, `psycopg`) and a migration tool such
   as Alembic to this project.
2. Replace the Mongo connection and collection operations in
   `src\quick_notes\database.py` and `src\quick_notes\store.py` with PostgreSQL
   tables/repository operations. Keep the existing API response shape.
3. Create `users` and `notes` tables with a unique username, a note-owner
   foreign key, and indexes for owner/archive/pin/update-time queries.
4. Back up MongoDB, migrate `quick_notes_users` and `quick_notes_notes`, and
   preserve each note's owner and timestamps. Mongo ObjectIds can be retained
   as text IDs or mapped to PostgreSQL UUIDs; update ID parsing accordingly.
5. Add a PostgreSQL connection setting (such as `DATABASE_URL`), configure it
   for the deployed service, and verify registration, login, and note CRUD
   against the migrated database before removing the Mongo deployment.

The MongoDB implementation remains the active backend until those code and
data-migration changes are made; the project does not currently have a
PostgreSQL runtime toggle.
