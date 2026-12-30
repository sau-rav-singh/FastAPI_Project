import pytest
from live_poll.ws_manager import ConnectionManager


class FakeWebSocket:
    def __init__(self):
        self.accepted = False
        self.messages = []

    async def accept(self):
        self.accepted = True

    async def send_json(self, message):
        self.messages.append(message)


@pytest.mark.asyncio
async def test_manager_isolates_rooms_and_broadcasts():
    manager = ConnectionManager()
    socket_a = FakeWebSocket()
    socket_b = FakeWebSocket()

    await manager.connect("poll-a", socket_a)
    await manager.connect("poll-b", socket_b)
    await manager.broadcast_to_room("poll-a", {"total_votes": 3})

    assert socket_a.messages == [{"total_votes": 3}]
    assert socket_b.messages == []
