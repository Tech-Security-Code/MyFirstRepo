import threading
import webbrowser
import uvicorn
from alembic.config import Config
from alembic import command
from app.database import Session
from app.models import User
from scripts.create_admin import main


if __name__ == "__main__":
    command.upgrade(Config("alembic.ini"), "head")
    with Session() as session:
        empty = session.query(User).first() is None
    if empty:
        main()
    threading.Timer(2.0, webbrowser.open, args=("http://127.0.0.1:8000",)).start()
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000)
