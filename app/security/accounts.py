import os
import secrets
import smtplib
from email.message import EmailMessage
from datetime import timedelta
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
import pyotp
from fastapi import APIRouter, Response
from pydantic import BaseModel, EmailStr, Field, ConfigDict
from app.config import PRIVATE, PROD
from app.dependencies import *

router = APIRouter(prefix="/api")
hasher = PasswordHasher()
ALL = "dashboard employees salary inventory customers sales finance analytics reports roles admin copilot"
ROLES = {
    "Super Admin": ALL,
    "Admin": ALL.replace(" admin ", " "),
    "Manager": "dashboard employees inventory customers sales analytics reports copilot",
    "Accountant": "dashboard inventory salary employees finance reports sales customers analytics copilot",
    "Employee": "inventory customers sales copilot",
}


def matches(user, password, otp=""):
    try:
        return hasher.verify(user.password, password) and (
            not user.otp or pyotp.TOTP(user.otp).verify(otp)
        )
    except (VerificationError, ValueError, TypeError):
        return False


def bootstrap(db, company, email, password):
    org = Organization(name=company, code=secrets.token_hex(10))
    db.add(org)
    db.flush()
    for title, actions in ROLES.items():
        role = Role(org=org.id, title=title)
        db.add(role)
        db.flush()
        for action in actions.split():
            db.add(Permission(org=org.id, role=role.id, action=action))
        if title == "Super Admin":
            owner = role.id
    user = User(org=org.id, name="Owner", email=email.lower(),
                password=hasher.hash(password), active=True, verified=True)
    db.add(user)
    db.flush()
    db.add(UserRole(org=org.id, user=user.id, role=owner))
    db.add(Setting(org=org.id, key="company", value={
        "name": company, "tax": "0", "currency": "INR", "timezone": "Asia/Kolkata"
    }))
    db.flush()
    return org.code


def mail(email, subject, body):
    host = os.getenv("SMTP_HOST")
    if not host:
        require(not PROD, "Email delivery is unavailable", 503)
        inbox = PRIVATE / "development-mail"
        inbox.mkdir(exist_ok=True, mode=0o700)
        (inbox / (digest(email) + ".txt")).write_text(
            "DEVELOPMENT MAIL ONLY\n" + subject + "\n" + body, encoding="utf8")
        return
    msg = EmailMessage()
    msg["From"] = os.environ["SMTP_FROM"]
    msg["To"] = email
    msg["Subject"] = subject
    msg.set_content(body)
    import ssl
    with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587")), timeout=12) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        smtp.send_message(msg)


def send_code(db, user, purpose):
    db.query(ResetToken).filter_by(user=user.id, purpose=purpose).delete()
    code = str(secrets.randbelow(90000000) + 10000000)
    db.add(ResetToken(user=user.id, org=user.org, purpose=purpose,
                      expires=now() + timedelta(minutes=10), digest=hasher.hash(code)))
    mail(user.email, "Nexora " + purpose, "Code valid for 10 minutes: " + code)


class Auth(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=254)
    email: EmailStr
    password: str = ""
    name: str = Field("", max_length=100)
    invite: str = ""
    code: str = ""
    otp: str = ""
    remember: bool = False


@router.post("/auth/{action}")
def auth(action: str, data: Auth, request: Request, response: Response,
         db: Session = Depends(database, scope="function")):
    email = str(data.email).lower()
    user = db.query(User).filter_by(email=email).with_for_update().first()
    if action in ("register", "reset"):
        require(len(data.password) >= 12, "Use at least 12 characters", 422)
    if action == "register":
        org = db.query(Organization).filter_by(code=data.invite).first()
        require(org and not user and data.name.strip(), "Check invitation and details", 400)
        user = User(org=org.id, email=email, name=data.name, password=hasher.hash(data.password))
        db.add(user)
        db.flush()
        role = db.query(Role).filter_by(org=org.id, title="Employee").one()
        db.add(UserRole(org=org.id, user=user.id, role=role.id))
        send_code(db, user, "verify")
        return {"message": "Verify the emailed code. Local mode uses private/development-mail."}
    if action in ("forgot", "resend"):
        if user:
            send_code(db, user, "reset" if action == "forgot" else "verify")
        return {"message": "If registered, check your inbox for the code."}
    require(user, "Invalid credentials", 401)
    if action in ("verify", "reset"):
        token = db.query(ResetToken).filter_by(user=user.id, purpose=action).with_for_update().first()
        require(token and token.expires > now() and token.attempts < 5, "Request a fresh code", 400)
        try:
            hasher.verify(token.digest, data.code)
        except VerificationError:
            token.attempts += 1
            db.commit()
            raise HTTPException(400, "Invalid code")
        db.delete(token)
        if action == "verify" and not user.verified:
            user.active = user.verified = True
        if action == "reset":
            user.password = hasher.hash(data.password)
            db.query(UserSession).filter_by(user=user.id).delete()
        return {"message": "Complete. Sign in again."}
    require(action == "login", "Unknown operation", 404)
    require(not user.locked or user.locked <= now(), "Try again later", 429)
    ctx = Context(db, user)
    if not matches(user, data.password, data.otp):
        user.failures += 1
        if user.failures >= 5:
            user.locked = now() + timedelta(minutes=15)
            user.failures = 0
            ctx.notify("Login locked for 15 minutes")
        ctx.audit("Failed login")
        db.commit()
        raise HTTPException(401, "Invalid credentials")
    require(user.active and user.verified, "Verify your email or contact the owner")
    user.failures = 0
    raw = secrets.token_urlsafe(32)
    seconds = 2592000 if data.remember else 28800
    ctx.query(UserSession).filter_by(token=digest(request.cookies.get("sid", ""))).delete()
    ctx.add(UserSession, user=user.id, token=digest(raw), csrf=secrets.token_hex(24),
            device=request.headers.get("user-agent", "")[:220],
            expires=now() + timedelta(seconds=seconds))
    ctx.audit("Login")
    ctx.notify("New login on " + request.headers.get("user-agent", "")[:90])
    response.set_cookie("sid", raw, httponly=True, secure=PROD, samesite="strict",
                        max_age=seconds if data.remember else None)
    return {"message": "Signed in"}


@router.get("/me")
def me(c: Context = Depends(current, scope="function")):
    result = dict(name=c.user.name, email=c.user.email, role=c.role.title,
                  rights=sorted(c.rights), csrf=c.session.csrf, company=c.company,
                  preferences=c.user.preferences, today=c.today(), otp=bool(c.user.otp),
                  notifications=[dict(id=n.id, text=n.message) for n in
                                 c.query(Notification).filter_by(user=c.user.id, seen=False)
                                 .order_by(Notification.id.desc()).limit(50)])
    if "admin" in c.rights:
        result["invite"] = c.db.get(Organization, c.org).code
    return result


@router.post("/logout")
def logout(response: Response, all_devices: bool = False, c: Context = Depends(current, scope="function")):
    sessions = c.query(UserSession).filter_by(user=c.user.id)
    if not all_devices:
        sessions = sessions.filter_by(id=c.session.id)
    sessions.delete()
    response.delete_cookie("sid")
    return {"message": "Signed out"}
