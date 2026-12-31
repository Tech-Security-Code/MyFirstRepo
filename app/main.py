from collections import defaultdict, deque
from pathlib import Path
from time import monotonic
from urllib.parse import urlparse
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import IntegrityError
from starlette.middleware.trustedhost import TrustedHostMiddleware
from app.config import ORIGIN, PROD
from app.routers import records, reports, settings
from app.security import accounts
from app.services import metrics, sales
from app.ai import copilot
from app.ml import forecast

from contextlib import asynccontextmanager
import os


@asynccontextmanager
async def lifespan(application):
    # The free service runs one process. Catch up when the instance wakes up.
    scheduler = None
    if PROD and os.getenv("RENDER")=="true":
        from apscheduler.schedulers.background import BackgroundScheduler
        from scripts.scheduler import daily
        from datetime import datetime, timezone
        scheduler = BackgroundScheduler(timezone="UTC")
        scheduler.add_job(daily,"interval",hours=1,next_run_time=datetime.now(timezone.utc),
                          max_instances=1,coalesce=True)
        scheduler.start()
    try:
        yield
    finally:
        if scheduler:
            scheduler.shutdown(wait=False)


app = FastAPI(lifespan=lifespan, title="Nexora AI", version="0.1.0", redoc_url=None)
root = Path(__file__).parent
templates = Jinja2Templates(directory=str(root/"templates"))
app.mount("/static", StaticFiles(directory=str(root/"static")), name="static")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=[urlparse(ORIGIN).hostname] +
                   ([] if PROD else ["localhost","127.0.0.1","testserver"]))
for module in (accounts, records, reports, settings, metrics, sales, copilot, forecast):
    app.include_router(module.router)

pages = {"auth":"Sign in","dashboard":"Overview","assistant":"Nexora Copilot","employees":"Employees","inventory":"Inventory","customers":"Customers","sales":"Sales & billing","finance":"Finance","analytics":"AI analytics","reports":"Reports","settings":"Settings"}
limits = defaultdict(deque)


@app.middleware("http")
async def guard(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api/"):
        sensitive = path.startswith(("/api/auth/","/api/security/","/api/recovery-code","/api/approve-code/"))
        bucket = limits[(request.client.host if request.client else "unknown", sensitive)]
        clock = monotonic()
        while bucket and bucket[0] < clock - 60:
            bucket.popleft()
        if len(bucket) >= (20 if sensitive else 400):
            return JSONResponse({"detail":"Try again in one minute"},429)
        bucket.append(clock)
        if request.method != "GET":
            if request.headers.get("origin",ORIGIN) != ORIGIN:
                return JSONResponse({"detail":"Origin mismatch"},403)
            length = request.headers.get("content-length","")
            if not length.isdecimal() or int(length)>2200000:
                return JSONResponse({"detail":"Invalid upload size"},413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    if path != "/docs":
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
    if PROD:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


@app.exception_handler(IntegrityError)
async def conflict(request, exc):
    return JSONResponse({"detail":"Duplicate or inconsistent record"},409)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail":"Check field values: "+", ".join(
        str(e["loc"][-1]) for e in exc.errors() if e["loc"])},422)


@app.get("/download/{filename}", include_in_schema=False)
def release(filename: str):
    from fastapi.responses import FileResponse
    kinds = {"Nexora-Setup.exe":"application/octet-stream",
             "Nexora.apk":"application/vnd.android.package-archive",
             "SHA256SUMS.txt":"text/plain"}
    for archive in ("Windows","Android","Website","Hosting","Nexora-AI"):
        kinds[archive+".zip"] = "application/zip"
    path = root.parent/"releases"/filename
    if filename not in kinds or not path.is_file():
        return JSONResponse({"detail":"No such release"},404)
    return FileResponse(path,media_type=kinds[filename],filename=filename)


@app.get("/health/ready", include_in_schema=False)
def ready():
    from app.database import engine
    from sqlalchemy import text
    with engine.connect() as connection:
        connection.execute(text("SELECT id FROM organizations LIMIT 1"))
    return {"ready": True}


@app.get("/", include_in_schema=False)
def index():
    return RedirectResponse("/dashboard")


@app.get("/{page}", include_in_schema=False)
def view(page: str, request: Request):
    if page not in pages:
        return JSONResponse({"detail":"Unknown page"},404)
    if page!="auth" and not request.cookies.get("sid"):
        return RedirectResponse("/auth")
    return templates.TemplateResponse(request=request, name=page+".html",
                                      context={"page":page, "pages":pages,
                                               "releases":(root.parent/"releases/Nexora.apk").exists()})
