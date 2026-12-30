"""Launch on loopback. Provision the first local owner in the browser."""
import os
import secrets
import threading
import time
import webbrowser

import uvicorn
from alembic import command
from alembic.config import Config
from app.database import Session
from app.models import User
from app.config import PROD, ORIGIN


def open_when_ready(server, url):
    for _ in range(600):
        if server.started:
            webbrowser.open(url)
            return
        time.sleep(.1)


if __name__ == "__main__":
    if PROD or ORIGIN != "http://127.0.0.1:8000":
        raise SystemExit("Desktop mode requires the default loopback origin.")
    command.upgrade(Config("alembic.ini"), "head")
    target = ORIGIN + "/"
    with Session() as session:
        if session.query(User).first() is None:
            os.environ["NEXORA_FIRST_RUN"] = secrets.token_urlsafe(32)
            target = ORIGIN + "/auth#owner=" + os.environ["NEXORA_FIRST_RUN"]
    from app.main import app
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8000))
    threading.Thread(target=open_when_ready, args=(server, target), daemon=True).start()
    server.run()
