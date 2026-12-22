"""Logs as JSON, one line per event. PRD 23.

In any file:
    log = logging.getLogger(__name__)
    log.info("Ball saved", extra={"seq": 812, "ms": 14})

Never log tokens, passwords, emails, chat text or API keys.
"""

import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime

from app.config import settings

# The id of the request being handled now.
# Many requests run at the same time, so a normal global variable would mix them up:
# request B would overwrite A's id while A waits for the database.
# A ContextVar keeps a separate value for each request.
request_id: ContextVar[str | None] = ContextVar("request_id", default=None)

# What every log record already contains. Anything else on it came from extra={...}
STANDARD_FIELDS = set(logging.makeLogRecord({}).__dict__) | {"message", "asctime", "color_message"}


class JsonFormatter(logging.Formatter):
    """Python creates a LogRecord for each log call. This turns it into one line of JSON."""

    def format(self, record: logging.LogRecord) -> str:
        # 1. The fields every line has. role and backend_id tell us which process wrote it
        line = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "role": settings.role,
            "backend_id": settings.backend_id,
        }

        # 2. The request id, if this happened during a request. Search the logs for one id
        #    to see everything that happened in that request
        if request_id.get() is not None:
            line["request_id"] = request_id.get()

        # 3. Whatever was passed as extra={...}, such as seq and ms
        for name, value in record.__dict__.items():
            if name not in STANDARD_FIELDS:
                line[name] = value

        # 4. The stack trace, if there was an error
        if record.exc_info:
            line["error"] = self.formatException(record.exc_info)

        # default=str: anything JSON doesn't know, such as a datetime, becomes text
        return json.dumps(line, default=str)


def setup_logging() -> None:
    """Call once when a process starts."""
    # A handler decides where logs go. Docker collects whatever is printed to stdout
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())

    # Every logger passes its records up to the root logger, so one handler here is enough
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(settings.log_level)

    # Uvicorn (the web server) has its own handlers. Remove them, so its lines are JSON too
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logger = logging.getLogger(name)
        logger.handlers = []
        logger.propagate = True

    # Caddy checks our health every few seconds, so a line per request would bury the rest
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    # These log full addresses, and Firebase puts our API key in the address.
    # We use httpx; the OpenAI package uses httpx2
    for name in ("httpx", "httpx2"):
        logging.getLogger(name).setLevel(logging.WARNING)
