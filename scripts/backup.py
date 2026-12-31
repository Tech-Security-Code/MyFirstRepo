"""Offline, single-organization SQLite backup and restoration."""
import argparse
import sqlite3
from pathlib import Path
from getpass import getpass
from datetime import datetime
from cryptography.fernet import Fernet
from app.config import PRIVATE
from app.database import Session,engine
from app.models import User,Organization
from app.security.accounts import matches
from app.dependencies import Context


def authenticate(action):
    with Session.begin() as db:
        if db.query(Organization).count()!=1:
            raise SystemExit("Single-organization SQLite only")
        user = db.query(User).filter_by(email=input("Owner email: ").strip().lower(),active=True).first()
        if not user or not matches(user,getpass("Current password: "),
                                   getpass("Authenticator code: ") if user.otp else ""):
            raise SystemExit("Authentication failed")
        c = Context(db,user)
        c.allow("admin")
        c.audit("Offline "+action+" requested")
        return user.email,db.get(Organization,c.org).code


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=["save","restore"])
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    if engine.dialect.name!="sqlite":
        raise SystemExit("Use your PostgreSQL backup service")
    email,code = authenticate(args.operation)
    path = Path(engine.url.database).resolve()
    engine.dispose()
    key = PRIVATE/"backup.key"
    if not key.exists() and args.operation=="save":
        with key.open("xb") as f:
            f.write(Fernet.generate_key())
        key.chmod(0o600)
    cipher = Fernet(key.read_bytes())
    with sqlite3.connect(path) as live:
        if args.operation=="save":
            with sqlite3.connect(":memory:") as snapshot:
                live.backup(snapshot)
                with args.archive.open("xb") as out:
                    out.write(cipher.encrypt(snapshot.serialize()))
            print("Keep private/backup.key separately in secure storage.")
            return
        with sqlite3.connect(":memory:") as image:
            image.deserialize(cipher.decrypt(args.archive.read_bytes()))
            orgs = image.execute("SELECT code FROM organizations").fetchall()
            if orgs!=[(code,)] or image.execute("PRAGMA integrity_check").fetchone()!=("ok",):
                raise SystemExit("Backup integrity or organization mismatch")
            if image.execute("PRAGMA foreign_key_check").fetchone():
                raise SystemExit("Broken references")
            if input("Server must be stopped. Type RESTORE to replace the database: ")!="RESTORE":
                raise SystemExit("Cancelled")
            with sqlite3.connect(":memory:") as before:
                live.backup(before)
                name = PRIVATE/("before-"+datetime.now().strftime("%Y%m%d%H%M%S")+".nx")
                with name.open("xb") as out:
                    out.write(cipher.encrypt(before.serialize()))
            image.execute("DELETE FROM sessions")
            image.execute("DELETE FROM reset_tokens")
            image.execute("INSERT INTO audit(org,user,action,created) "
                          "SELECT org,id,?,CURRENT_TIMESTAMP FROM users WHERE email=?",
                          ("Offline database restored",email))
            image.commit()
            image.backup(live)


if __name__=="__main__":
    main()
