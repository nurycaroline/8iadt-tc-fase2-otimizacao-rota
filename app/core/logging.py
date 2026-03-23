"""Application-wide logging configuration."""

import asyncio
import logging
import sys
from typing import Any


def setup_logging(level: int = logging.INFO) -> None:
    """Configure root and app loggers so all `app.*` output is visible."""
    fmt = "%(asctime)s %(levelname)s %(name)s — %(message)s"
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(fmt, datefmt="%H:%M:%S"))

    root = logging.getLogger()
    root.setLevel(level)
    # Avoid duplicate handlers on repeated calls (e.g. test reloads)
    if not root.handlers:
        root.addHandler(handler)

    # Ensure our app loggers inherit the level
    logging.getLogger("app").setLevel(level)

    # Quiet noisy third-party loggers
    for name in ("uvicorn.access", "httpcore", "httpx"):
        logging.getLogger(name).setLevel(logging.WARNING)


def install_asyncio_exception_handler(loop: asyncio.AbstractEventLoop) -> None:
    """Log asyncio errors (including unhandled Task exceptions) via the app logger."""
    prev = loop.get_exception_handler()
    log = logging.getLogger("app.asyncio")

    def _handler(event_loop: asyncio.AbstractEventLoop, context: dict[str, Any]) -> None:
        exc = context.get("exception")
        msg = context.get("message", "asyncio error")
        if exc is not None:
            log.error("%s", msg, exc_info=exc)
        else:
            log.error("%s | context=%s", msg, context)
        if prev is not None:
            prev(event_loop, context)
        else:
            event_loop.default_exception_handler(context)

    loop.set_exception_handler(_handler)
