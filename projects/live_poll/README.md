## OJAS Live Poll

Live polling for OJAS with MongoDB persistence and WebSocket broadcasts.

### Setup

1. Create a MongoDB Atlas cluster and database user. In Atlas **Network Access**,
   allow your current IP address.
2. Copy `.env.example` to `.env` inside `projects\live_poll`, then replace
   `MONGO_URI` with the connection string Atlas provides. URL-encode special
   characters in the database user's password. Keep `.env` private; it is
   excluded from Git.
3. From the repository root, install dependencies:

   ```powershell
   uv sync --all-packages
   ```

### Run

```powershell
uv run --project projects\live_poll live-poll
```

Open `http://127.0.0.1:8000/`. Create a poll, open the phone voting view, and
open the results view for a live animated display. If the connection fails,
check Atlas **Network Access**, database credentials, and the URI in `.env`.

### API

- `POST /polls/` create a poll
- `GET /polls/{poll_id}` get a poll
- `POST /polls/{poll_id}/vote` cast a vote
- `WS /ws/polls/{poll_id}` receive live updates
- `GET /health` check application and MongoDB connectivity
