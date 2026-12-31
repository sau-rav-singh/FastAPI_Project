from collections import defaultdict

from fastapi import WebSocket, WebSocketDisconnect


class ConnectionManager:
    def __init__(self) -> None:
        self.rooms: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, poll_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self.rooms[poll_id].add(websocket)

    def disconnect(self, poll_id: str, websocket: WebSocket) -> None:
        room = self.rooms.get(poll_id)
        if room is None:
            return
        room.discard(websocket)
        if not room:
            self.rooms.pop(poll_id, None)

    async def broadcast_to_room(self, poll_id: str, message: dict) -> None:
        disconnected: list[WebSocket] = []
        for websocket in list(self.rooms.get(poll_id, set())):
            try:
                await websocket.send_json(message)
            except WebSocketDisconnect:
                disconnected.append(websocket)
        for websocket in disconnected:
            self.disconnect(poll_id, websocket)
