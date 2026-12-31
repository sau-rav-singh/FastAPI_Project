Build a complete, runnable FastAPI live polling web application for an IIT Bombay fest where audience members vote from their phones and results update in real time on a big screen without any page refresh.

### Core Requirements
- REST API to create polls and cast votes.
- WebSocket endpoint that broadcasts live vote updates to all connected clients in the relevant poll room.
- Live HTML frontend (using Vanilla JS) with animated vote bars that update smoothly without page reloads.
- `ConnectionManager` pattern to manage and isolate multiple WebSocket rooms (e.g., per `poll_id`).

### Tech Stack
- Backend: FastAPI + Uvicorn
- Database: MongoDB with Motor (async MongoDB driver)
- Real-time: Built-in FastAPI WebSockets
- Frontend: HTML + CSS + Vanilla JS (served by FastAPI or static files)

### Architecture & Data Flow
1. Client creates a poll via `POST /polls/` -> persisted in MongoDB.
2. Client casts a vote via `POST /polls/{id}/vote` -> atomically increments the vote count in MongoDB -> triggers a broadcast through `ConnectionManager` for that poll room.
3. Connected clients subscribed via WebSocket receive the updated poll counts/percentages immediately and animate the vote bars.

### Expected Deliverables
- Clean project structure (`main.py`, `database.py`, `models.py`/`schemas.py`, `ws_manager.py`, `templates/` or `static/`, `requirements.txt`, `.env.example`).
- Pydantic request/response models and proper ObjectId / error handling (404 for missing poll/option, validation errors).
- `ConnectionManager` supporting `connect`, `disconnect`, and `broadcast_to_room(poll_id, message)` with safe cleanup of disconnected sockets.
- A simple UI to create a poll, share/open a voting view, and open a big-screen live results view with auto-reconnect on WebSocket drop.
- Brief setup and run instructions (MongoDB connection, `pip install`, `uvicorn` command).