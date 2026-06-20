"""
Minimal Flask server whose only job is to satisfy Render's Web Service
requirement that something is listening on a port.

Render's "Web Service" type expects the container to bind to
$PORT (default 1000 here) and respond to HTTP requests, or it considers
the deploy unhealthy and keeps restarting it. The actual bot logic in
bot.py is a gateway connection to Discord and has nothing to do with
HTTP -- this file exists purely as a decoy/keepalive so Render's health
check is happy. If you deploy this as a Render "Background Worker"
instead, you don't need this at all (workers don't require a port).

Runs in its own thread so it never blocks the asyncio event loop that
the Discord bot runs on.
"""

import logging
import os
import threading

from flask import Flask

log = logging.getLogger("copyemoji.webserver")

app = Flask(__name__)
PORT = int(os.environ.get("PORT", 1000))


@app.route("/")
def index():
    return {"status": "ok", "service": "copyemoji-bot"}, 200


@app.route("/health")
def health():
    return {"status": "healthy"}, 200


def _run():
    # use_reloader must stay off -- it spawns a second process otherwise,
    # which would try to log in to Discord twice with the same token.
    app.run(host="0.0.0.0", port=PORT, debug=False, use_reloader=False)


def start_keepalive_server() -> threading.Thread:
    thread = threading.Thread(target=_run, daemon=True)
    thread.start()
    log.info("Flask keepalive server listening on 0.0.0.0:%d", PORT)
    return thread
