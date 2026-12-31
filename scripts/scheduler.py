"""Run a single scheduler process beside the web server."""
from datetime import timedelta
from calendar import monthrange
import logging
import os
from apscheduler.schedulers.blocking import BlockingScheduler
from app.database import Session
from app.dependencies import Context
from app.models import Organization, UserRole, User, Role, Expense, Order, Setting
from app.security.accounts import mail
from app.services.metrics import summary


def next_month(day, requested):
    first = (day.replace(day=28)+timedelta(days=4)).replace(day=1)
    return first.replace(day=min(requested,monthrange(first.year,first.month)[1]))


def run_for(org):
    with Session.begin() as db:
        role = db.query(Role).filter_by(org=org,title="Super Admin").one()
        assignment = db.query(UserRole).filter_by(org=org,role=role.id).first()
        owner = db.query(User).filter_by(org=org,id=assignment.user,active=True).one()
        c = Context(db,owner)
        today = c.today()
        marker = c.query(Setting).filter_by(key="scheduled").first()
        if marker and marker.value.get("day")==str(today):
            return
        for entry in c.query(Expense).filter_by(recurring=True,reversed=False,source=None).all():
            day = next_month(entry.day,entry.day.day)
            while day <= today:
                if not c.query(Expense).filter_by(source=entry.id,day=day).first():
                    c.add(Expense,source=entry.id,day=day,amount=entry.amount,
                          category=entry.category,notes=entry.notes,recurring=False)
                    c.audit(f"Recurring expense {entry.id} posted on {day}")
                day = next_month(day,entry.day.day)
        due = sum(o.total-o.paid for o in c.query(Order).filter_by(status="Open"))
        if due:
            c.notify(f"Outstanding payments: {due}", "sales")
        if not marker:
            marker = c.add(Setting,key="scheduled",value={})
        marker.value = {"day": str(today)}
        if os.getenv("EMAIL_REPORTS")=="1":
            yesterday = today-timedelta(days=1)
            stats = summary(c,yesterday,yesterday)
            mail(owner.email,"Nexora daily report "+str(yesterday),
                 "\n".join(f"{k}: {v}" for k,v in stats.items()))


def daily():
    with Session() as db:
        ids = [r.id for r in db.query(Organization)]
    for org in ids:
        try:
            run_for(org)
        except Exception:
            logging.error("Scheduled job failed for organization %d",org)


if __name__=="__main__":
    daily()
    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(daily,"interval",hours=1,max_instances=1)
    scheduler.start()
