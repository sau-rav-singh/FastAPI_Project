"""Shared JSON logging configuration and file rotation."""

import json
import logging
import logging.config
import os
import re
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from pathlib import Path

request_id_context: ContextVar[str] = ContextVar("request_id", default="-")
IST = timezone(timedelta(hours=5, minutes=30), name="IST")


class JsonFormatter(logging.Formatter):
    """Format log records as indented JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "timestamp": datetime.now(IST).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", "-"),
        }
        for field in (
                "event",
                "method",
                "path",
                "status_code",
                "duration_ms",
                "exception_type",
                "response",
                "response_omitted",
        ):
            if hasattr(record, field):
                log_entry[field] = getattr(record, field)
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_entry, ensure_ascii=False, indent=2)


class RequestContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_context.get()
        return True


class DailySizeRotatingFileHandler(logging.Handler):
    def __init__(self, directory: str, max_bytes: int, service_name: str):
        super().__init__()
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.max_bytes = max_bytes
        self.service_name = service_name
        self.current_date: str | None = None
        self.segment = 0
        self.stream = None
        self.entry_count = 0

    def _segment_path(self, date: str, segment: int) -> Path:
        suffix = f".{segment}" if segment else ""
        return self.directory / f"{self.service_name}-{date}{suffix}.json"

    @staticmethod
    def _read_entries(path: Path) -> list[object]:
        content = path.read_text(encoding="utf-8")
        try:
            entries = json.loads(content)
        except json.JSONDecodeError:
            decoder = json.JSONDecoder()
            entries = []
            offset = 0
            while offset < len(content):
                if content[offset].isspace() or content[offset] in ",[]":
                    offset += 1
                    continue
                entry, offset = decoder.raw_decode(content, offset)
                entries.append(entry)
        if not isinstance(entries, list):
            raise ValueError(f"Log file is not a JSON array: {path}")
        return entries

    def _write_empty_array(self, path: Path) -> None:
        self.stream = path.open("w+b")
        self.stream.write(b"[\n]\n")
        self.stream.flush()
        self.entry_count = 0

    def _open_for_date(self, date: str) -> None:
        segment = 0
        while self._segment_path(date, segment).exists():
            segment += 1
        latest_segment = segment - 1
        path = self._segment_path(date, segment)
        if latest_segment >= 0:
            latest_path = self._segment_path(date, latest_segment)
            if latest_path.stat().st_size < self.max_bytes:
                try:
                    entries = self._read_entries(latest_path)
                except (json.JSONDecodeError, ValueError):
                    pass
                else:
                    path = latest_path
                    self.segment = latest_segment
                    self.stream = path.open("w+b")
                    self.stream.write(
                        (json.dumps(entries, ensure_ascii=False, indent=2) + "\n")
                        .encode("utf-8")
                    )
                    self.stream.flush()
                    self.entry_count = len(entries)

        self.current_date = date
        if self.stream is None:
            self.segment = segment
            self._write_empty_array(path)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            formatted = self.format(record)
            today = datetime.now(IST).date().isoformat()
            if self.current_date != today or self.stream is None:
                if self.stream is not None:
                    self.stream.close()
                    self.stream = None
                self._open_for_date(today)

            self.stream.seek(0, os.SEEK_END)
            current_size = self.stream.tell()
            separator = ",\n" if self.entry_count else ""
            addition = f"{separator}{formatted}\n]\n".encode("utf-8")
            if self.entry_count and current_size - 2 + len(addition) > self.max_bytes:
                self.stream.close()
                self.segment += 1
                self.stream = self._segment_path(today, self.segment).open(
                    "w+b",
                )
                self.stream.write(b"[\n]\n")
                self.entry_count = 0
                current_size = self.stream.tell()
                addition = f"{formatted}\n]\n".encode("utf-8")

            self.stream.seek(current_size - 2)
            self.stream.truncate()
            self.stream.write(addition)
            self.entry_count += 1
            self.flush()
        except Exception:  # noqa: BLE001
            self.handleError(record)

    def flush(self) -> None:
        if self.stream is not None:
            self.stream.flush()

    def close(self) -> None:
        if self.stream is not None:
            self.stream.close()
            self.stream = None
        super().close()


def configure_logging(service_name: str = "fastapi-service") -> None:
    level = os.getenv("LOG_LEVEL", "INFO").upper()
    project_root = Path(__file__).resolve().parents[4]
    log_directory = Path(os.getenv("LOG_DIR", project_root / "logs"))
    service_name = os.getenv("SERVICE_NAME", service_name)
    service_name = re.sub(r"[^A-Za-z0-9_-]+", "-", service_name).strip("-").lower()
    if not service_name:
        raise ValueError("SERVICE_NAME must contain at least one letter or number")
    logging.config.dictConfig({
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {"json": {"()": JsonFormatter}},
        "filters": {"request_context": {"()": RequestContextFilter}},
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "stream": "ext://sys.stdout",
                "formatter": "json",
                "filters": ["request_context"],
            },
            "file": {
                "()": DailySizeRotatingFileHandler,
                "directory": str(log_directory),
                "max_bytes": 5 * 1024 * 1024,
                "service_name": service_name,
                "formatter": "json",
                "filters": ["request_context"],
            },
        },
        "root": {"level": level, "handlers": ["console", "file"]},
        "loggers": {
            "uvicorn": {"level": level, "handlers": [], "propagate": True},
            "uvicorn.error": {"level": level, "handlers": [], "propagate": True},
            "uvicorn.access": {
                "level": "CRITICAL",
                "handlers": [],
                "propagate": False,
                "disabled": True,
            },
        },
    })
