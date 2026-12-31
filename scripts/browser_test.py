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
            assert db.query(Base.metadata.tables["users"]).first() is None
        os.environ["NEXORA_FIRST_RUN"] = secrets.token_urlsafe(32)
        server = uvicorn.Server(uvicorn.Config(app,host="127.0.0.1",port=8765))
        worker = threading.Thread(target=server.run,daemon=True)
        worker.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(.1)
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
                page = browser.new_page()
                page.set_default_timeout(12000)
                errors = []
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.on("response",lambda r:errors.append(str(r.status)+" "+r.url)
                        if r.status>=400 and "/api/" in r.url else None)
                base = os.environ["PUBLIC_ORIGIN"]
                page.goto(base+"/auth#owner="+os.environ["NEXORA_FIRST_RUN"])
                page.fill("[name=email]","owner@example.org")
                page.fill("[name=name]","Browser test")
                page.fill("[name=password]",password)
                page.click("#auth button.primary")
                page.wait_for_selector("[name=remember]")
                assert "owner=" not in page.url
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
                page.on("dialog", lambda dialog: dialog.accept())

                def visit(slug):
                    page.goto(base+"/"+slug, wait_until="networkidle")
                    page.wait_for_selector("#content > *")

                def click(title):
                    page.get_by_role("button",name=title,exact=True).first.click()

                def save(values):
                    for key,value in values.items():
                        page.fill("#modal [name="+key+"]",str(value))
                    page.locator("#modal form .primary").click()
                    page.wait_for_selector("dialog[open]",state="hidden")

                visit("employees")
                click("＋ Add")
                save({"name":"Test staff","joined":"2025-01-01"})
                page.get_by_text("Test staff",exact=True).wait_for()
                visit("customers")
                click("＋ Add")
                save({"name":"Test buyer"})
                page.get_by_text("Test buyer",exact=True).wait_for()
                visit("inventory")
                click("＋ Add")
                save({"name":"Journal","cost":30,"price":50,"minimum":2})
                click("Stock ±")
                save({"delta":10,"reason":"Opening"})
                page.add_init_script("Object.defineProperty(window.crypto, 'randomUUID', {value: undefined});")
                visit("sales")
                click("＋ New order")
                page.fill("#modal [name=qty]","2")
                page.fill("#modal [name=paid]","80")
                click("Issue invoice")
                with page.expect_download() as invoice:
                    page.get_by_text("Invoice PDF",exact=True).click()
                assert invoice.value.path().read_bytes().startswith(b"%PDF")
                visit("sales")
                click("Pay")
                save({"amount":20})
                page.locator("td").filter(has_text="Paid").first.wait_for()
                visit("finance")
                click("＋ Add")
                save({"category":"Shipping","amount":10})
                visit("dashboard")
                page.wait_for_selector(".cards strong")
                assert page.locator("canvas").count() >= 4
                visit("assistant")
                page.fill("#content form:first-of-type [name=question]","Today's sales")
                click("Ask Copilot")
                page.locator("pre").filter(has_text="get_total_sales").wait_for()
                visit("analytics")
                click("Train & evaluate")
                page.get_by_text("No completed months",exact=True).first.wait_for()
                visit("reports")
                assert page.locator("a[href*='/api/reports/']").count()>=4
                visit("settings")
                click("Sessions")
                page.wait_for_selector("td")
                page.set_viewport_size({"width":390,"height":844})
                page.click("#menu")
                page.locator("nav a[href='/inventory']").click()
                page.wait_for_url(base+"/inventory")
                page.click("#account")
                click("Log out")
                page.wait_for_url(base+"/auth")
                browser.close()
                assert not errors, errors
        finally:
            server.should_exit = True
            worker.join(timeout=10)
            engine.dispose()


if __name__=="__main__":
    main()
