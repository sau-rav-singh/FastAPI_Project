import json
import logging
from datetime import datetime

from fastapi_service_core.logging_setup import (
    DailySizeRotatingFileHandler,
    IST,
    JsonFormatter,
)


def _record(message: str) -> logging.LogRecord:
    return logging.LogRecord("test", logging.INFO, __file__, 1, message, (), None)


def _handler(directory) -> DailySizeRotatingFileHandler:
    handler = DailySizeRotatingFileHandler(str(directory), 4096, "test")
    handler.setFormatter(JsonFormatter())
    return handler


def test_log_file_is_valid_json_while_writing_and_after_restart(tmp_path):
    handler = _handler(tmp_path)
    handler.emit(_record("first"))
    log_path = next(tmp_path.glob("*.json"))
    assert [entry["message"] for entry in json.loads(log_path.read_text())] == [
        "first",
    ]

    handler.emit(_record("second"))
    assert [entry["message"] for entry in json.loads(log_path.read_text())] == [
        "first",
        "second",
    ]
    handler.close()

    restarted_handler = _handler(tmp_path)
    restarted_handler.emit(_record("third"))
    assert [entry["message"] for entry in json.loads(log_path.read_text())] == [
        "first",
        "second",
        "third",
    ]
    restarted_handler.close()


def test_existing_malformed_array_is_repaired_when_appending(tmp_path):
    date = datetime.now(IST).date().isoformat()
    log_path = tmp_path / f"test-{date}.json"
    first = json.dumps({"message": "first"})
    second = json.dumps({"message": "second"})
    log_path.write_text(f"[\n{first}\n{second}\n]\n", encoding="utf-8")

    handler = _handler(tmp_path)
    handler.emit(_record("third"))

    assert [entry["message"] for entry in json.loads(log_path.read_text())] == [
        "first",
        "second",
        "third",
    ]
    handler.close()
