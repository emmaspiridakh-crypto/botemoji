import logging
import sys


def setup_logging(level: int = logging.INFO) -> None:
    """
    Configure root logging to write to stdout with immediate flushing.

    Render (and most container hosts) buffer stdout unless it's flushed
    explicitly or the stream is line-buffered. We attach a StreamHandler
    pointed at sys.stdout and force a flush after every emit so logs show
    up in the Render dashboard in real time instead of arriving in delayed
    chunks.
    """
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )

    original_emit = handler.emit

    def emit_and_flush(record):
        original_emit(record)
        handler.flush()

    handler.emit = emit_and_flush

    root = logging.getLogger()
    root.setLevel(level)
    root.handlers.clear()
    root.addHandler(handler)

    # discord.py's own loggers are noisy at INFO for gateway heartbeats;
    # keep them at WARNING so Render logs stay readable.
    logging.getLogger("discord.gateway").setLevel(logging.WARNING)
    logging.getLogger("discord.client").setLevel(logging.WARNING)
