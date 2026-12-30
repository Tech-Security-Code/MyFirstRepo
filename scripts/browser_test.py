"""Exercise real browser navigation against an isolated temporary SQLite server."""
from pathlib import Path
import os
import tempfile
import threading
import time
import secrets
from playwright.sync_api import sync_playwright
import uvicorn


def main():
    with tempfile.TemporaryDirectory() as folder:
        os.environ["DATABASE_URL"] = "sqlite:///" + (Path(folder)/"browser.db").as_posix()
        os.environ["PRODUCTION"] = "0"
        os.environ["PUBLIC_ORIGIN"] = "http://127.0.0.1:8765"
        from app.main import app, pages
        from app.database import engine, Session
        from app.models import Base
        from app.security.accounts import bootstrap
        Base.metadata.create_all(engine)
        password = secrets.token_urlsafe(24)
        with Session.begin() as db:
            bootstrap(db,"Browser test","owner@example.org",password)
        server = uvicorn.Server(uvicorn.Config(app,host="127.0.0.1",port=8765))
        worker = threading.Thread(target=server.run,daemon=True)
        worker.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(.1)
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                page = browser.new_page()
                errors = []
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.on("response",lambda r:errors.append(str(r.status)+" "+r.url)
                        if r.status>=400 and "/api/" in r.url else None)
                base = os.environ["PUBLIC_ORIGIN"]
                page.goto(base+"/auth")
                page.fill("[name=email]","owner@example.org")
                page.fill("[name=password]",password)
                page.click("#auth button.primary")
                page.wait_for_url(base+"/dashboard")
                for slug in pages:
                    if slug=="auth":
                        continue
                    page.goto(base+"/"+slug,wait_until="networkidle")
                    page.wait_for_selector("#content > *")
                    assert page.url==base+"/"+slug
                browser.close()
                assert not errors, errors
        finally:
            server.should_exit = True
            worker.join(timeout=10)
            engine.dispose()


if __name__=="__main__":
    main()
