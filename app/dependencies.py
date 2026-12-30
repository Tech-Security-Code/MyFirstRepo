from datetime import datetime
from zoneinfo import ZoneInfo
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session
from hashlib import sha256
from secrets import compare_digest
from .database import database
from .models import *


def require(condition, detail="Access denied", code=403):
    if not condition:
        raise HTTPException(code, detail)


def digest(value):
    return sha256(value.encode()).hexdigest()


class Context:
    def __init__(self, db, user, session=None):
        self.db = db
        self.user = user
        self.org = user.org
        self.session = session
        assignment = self.query(UserRole).filter_by(user=user.id).one()
        self.role = self.get(Role, assignment.role)
        self.rights = {p.action for p in self.query(Permission).filter_by(role=self.role.id)}
        settings = self.query(Setting).filter_by(key="company").first()
        self.company = settings.value if settings else {}
        self.zone = ZoneInfo(self.company.get("timezone", "Asia/Kolkata"))

    def today(self):
        return datetime.now(self.zone).date()

    def query(self, model):
        return self.db.query(model).filter_by(org=self.org)

    def get(self, model, key):
        row = self.query(model).filter_by(id=key).first()
        require(row, "Record unavailable", 404)
        return row

    def allow(self, action):
        require(action in self.rights)

    def add(self, model, **values):
        row = model(org=self.org, **values)
        self.db.add(row)
        self.db.flush()
        return row

    def audit(self, message):
        self.add(AuditLog, user=self.user.id, action=message[:490])

    def notify(self, message, permission=None):
        users = [self.user.id]
        if permission:
            users = [a.user for a in self.query(UserRole).join(
                Permission, UserRole.role == Permission.role
            ).filter(Permission.action == permission, Permission.org == self.org)]
        for uid in users:
            self.add(Notification, user=uid, message=message[:490])


def current(request: Request, db: Session = Depends(database, scope="function")):
    key = digest(request.cookies.get("sid", ""))
    session = db.query(UserSession).filter_by(token=key).first()
    require(session and session.expires > now(), "Please sign in", 401)
    user = db.get(User, session.user)
    require(user and user.active and user.verified and user.org == session.org)
    if request.method != "GET":
        require(compare_digest(session.csrf, request.headers.get("x-csrf", "")))
    return Context(db, user, session)
