import pytest
from live_poll.models import PollCreate
from pydantic import ValidationError


def test_poll_create_rejects_duplicate_options():
    with pytest.raises(ValidationError):
        PollCreate(
            title="Choose",
            options=[{"label": "A"}, {"label": "a"}],
        )


def test_poll_create_accepts_valid_options():
    poll = PollCreate(title="Choose", options=[{"label": "A"}, {"label": "B"}])
    assert poll.title == "Choose"
    assert [option.label for option in poll.options] == ["A", "B"]
