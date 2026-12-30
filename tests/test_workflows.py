from datetime import date
from io import BytesIO
from PIL import Image
from app.database import Session
from app.models import Expense
from scripts.scheduler import run_for, next_month


def test_readiness(owner):
    assert owner.get("/health/ready").json() == {"ready":True}


def test_browser_cannot_grant_owner(client):
    r = client.post("/api/auth/owner",json={
        "name":"Uninvited", "email":"nobody@example.org", "password":"a-long-test-pass"})
    assert r.status_code == 403


def test_attendance_and_leave(owner):
    def create(kind, **values):
        return owner.post("/api/data/"+kind,json=values)
    assert create("employees",name="Asha",joined="2025-01-01").is_success
    assert create("attendance",employee=1).is_success
    assert create("attendance",employee=1).status_code==409
    assert owner.post("/api/action/attendance/1/Checkout",json={}).is_success
    assert create("leave",employee=1,start="2026-02-01",end="2026-02-03",reason="Personal").is_success
    assert owner.post("/api/action/leave/1/Approved",json={}).is_success
    assert owner.post("/api/action/leave/1/Rejected",json={}).status_code==409
    assert create("salaries",employee=1,amount="1000.00").is_success
    assert owner.get("/api/salary/1").content.startswith(b"%PDF")


def test_validated_photo_and_barcode(catalog):
    buf = BytesIO()
    Image.new("RGB",(30,30),"blue").save(buf,"PNG")
    url = "/api/photo/products/1"
    assert catalog.post(url,files={"file":("blue.png",buf.getvalue())}).is_success
    assert catalog.get(url).headers["content-type"]=="image/jpeg"
    assert catalog.get("/api/barcode/1").content.startswith(b"%PDF")


def test_csv_atomic_import(owner):
    source = b"name,sku,price,cost,minimum,stock\nPens,P1,20,10,1,3\n"
    def upload(data):
        return owner.post("/api/import",files={"file":("stock.csv",data)})
    assert upload(source+b"Book,B2,5,2,1,-1\n").status_code==422
    assert not owner.get("/api/data/products").json()
    assert upload(source).is_success
    assert owner.get("/api/data/products").json()[0]["stock"]==3


def test_budget_and_reversal(owner):
    today=owner.get("/api/me").json()["today"]
    assert owner.post("/api/data/budgets",json={"month":today,"amount":20}).is_success
    for table,value in [("income",50),("expenses",30)]:
        assert owner.post("/api/data/"+table,json={
            "category":"Services","day":today,"amount":value}).is_success
    url=f"/api/dashboard?start={today}&end={today}"
    assert float(owner.get(url).json()["stats"]["Net profit"])==20
    assert owner.post("/api/action/expenses/1/Reverse",json={}).is_success
    assert float(owner.get(url).json()["stats"]["Net profit"])==50
    assert owner.post("/api/read/0",json={}).is_success
    assert not owner.get("/api/me").json()["notifications"]


def test_month_end_and_recurring(owner,monkeypatch):
    monkeypatch.setenv("EMAIL_REPORTS","0")
    assert next_month(date(2024,1,31),31)==date(2024,2,29)
    assert next_month(date(2024,2,29),31)==date(2024,3,31)
    today=date.fromisoformat(owner.get("/api/me").json()["today"])
    from datetime import timedelta
    previous=(today.replace(day=1)-timedelta(days=1)).replace(day=1)
    assert owner.post("/api/data/expenses",json={"category":"Rent","amount":100,
                      "day":str(previous),"recurring":True}).is_success
    run_for(1)
    run_for(1)
    with Session() as db:
        assert db.query(Expense).count()==2


def test_chat_and_excerpts(owner):
    first=owner.post("/api/chat",json={"question":"आजची विक्री किती?","language":"mr"}).json()
    assert "get_total_sales" in first["answer"]
    key=first["id"]
    assert owner.post(f"/api/chat/{key}?title=Sales",json={}).is_success
    assert owner.get("/api/chat").json()[0]["title"]=="Sales"
    assert owner.post(f"/api/chat/{key}",json={}).is_success
    assert not owner.get("/api/chat").json()
    doc=owner.post("/api/document",data={"question":"Pens"},
                   files={"file":("input.csv",b"Pens sold,10\nBooks sold,11")})
    assert doc.json()["matching_excerpts"]==["Pens sold,10"]


def test_security_and_profile(owner):
    assert owner.post("/api/profile",json={
        "name":"Owner","language":"mr","theme":"light","alerts":False}).is_success
    assert owner.get("/api/me").json()["preferences"]["language"]=="mr"
    assert owner.post("/api/logout?all_devices=true",json={}).is_success
    assert owner.get("/api/me").status_code==401


def test_single_use_recovery(owner):
    from conftest import PASSWORD,login
    code=owner.post("/api/recovery-code",json={"password":PASSWORD}).json()["code"]
    data={"email":"owner@example.org","code":code,"password":PASSWORD+"new"}
    assert owner.post("/api/auth/reset",json=data).is_success
    assert owner.post("/api/auth/reset",json=data).status_code==400
    assert owner.get("/api/me").status_code==401
    login(owner,data["email"],data["password"])


def test_owner_verifies_employee_without_smtp(owner,monkeypatch):
    from conftest import PASSWORD
    monkeypatch.delenv("SMTP_HOST",raising=False)
    monkeypatch.setattr("app.security.accounts.PROD",True)
    monkeypatch.setattr("app.routers.settings.PROD",True)
    data={"email":"staff@example.org","invite":owner.invite,"password":PASSWORD,"name":"New staff"}
    assert owner.post("/api/auth/register",json=data).is_success
    response=owner.post("/api/approve-code/2",json={"password":PASSWORD})
    assert response.is_success
    data["code"]=response.json()["code"]
    assert owner.post("/api/auth/verify",json=data).is_success
    assert owner.post("/api/approve-code/2",json={"password":PASSWORD}).status_code==409
