## To Do

A personal task manager with task lists, due dates, notes, subtasks, Important,
My Day, Completed, and Planned views. The Vanilla frontend uses the FastAPI API
and MongoDB data.

Run from the repository root:

```powershell
Copy-Item projects\task_crud\.env.example projects\task_crud\.env
# Set the JWT secret before starting.
uv sync --package task-crud --no-dev
uv run --project projects\task_crud task-crud
```

For initial account setup, temporarily set
`TASK_CRUD_REGISTRATION_ENABLED=true` in `projects\task_crud\.env`, create your
first account, then set it back to `false` and restart the app.

Open `http://127.0.0.1:8000/` for the To Do UI, or
`http://127.0.0.1:8000/docs` to explore the API. The UI has a persistent
light/dark theme toggle. The first registered account is the admin; later
accounts are regular users while registration is enabled. Registration is
disabled by default.

`POST /auth/login` accepts JSON username/password and returns a JWT. Lists and
tasks are private to the authenticated account. Admins can create, list, read,
update, and delete tasks. Regular users can create, list, read, and update
their tasks but cannot delete them. Passwords are stored as salted PBKDF2
hashes in MongoDB, using the same helper as Quick Notes.

The API supports `GET /tasks?view=my_day&page=1&page_size=20` and filters by
`status`, `list_id`, or smart view (`all`, `my_day`, `important`, `planned`,
`completed`). Page size defaults to 20 and is capped at 100. Custom lists can
be created per account; every account gets a protected default `Tasks` list.
Tasks support status, due dates, notes, Important, My Day, and nested subtasks.
My Day is based on the server's current local date.

## MongoDB

Task lists and tasks persist in MongoDB collections `task_crud_lists` and
`task_crud_tasks`. Subtasks are embedded in their task document. The app uses
the same settings as Quick Notes: `MONGO_URI` (default
`mongodb://127.0.0.1:27017`), `MONGO_DB` (default `live_poll`), and
`MONGO_SERVER_SELECTION_TIMEOUT_MS` (default `5000`). Copy
`projects\task_crud\.env.example` to `projects\task_crud\.env` and set the
MongoDB URI and a random `TASK_CRUD_JWT_SECRET` there. The app refuses to
start if the JWT secret is missing or still an example value. User credentials
are stored in MongoDB collection `task_crud_users`; no app password is kept in
`.env`. Each app reads its own `.env`; both can use the same MongoDB database
because their collection names are separate.
On the first successful MongoDB-backed request, existing data in
`projects\task_crud\data\task_crud.sqlite3` is imported once and the SQLite file
is retained as a backup.

Keep `.env` private and use HTTPS whenever the app can be reached from outside
your computer. See the repository's deployment guide for the Oracle VM setup.
