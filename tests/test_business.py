from uuid import uuid4
import pytest
from decimal import Decimal
from datetime import date
from app.ml.forecast import train
from app.ai.copilot import provider
from app.database import Session
from app.security.accounts import bootstrap
from conftest import login, PASSWORD


def test_unauthorized(client):
    assert client.get("/api/data/products").status_code == 401
    assert client.post("/api/auth/login",json={
        "email":"owner@example.org","password":"incorrect"}).status_code == 401


def test_logout_and_csrf(owner):
    csrf = owner.headers.pop("X-CSRF")
    assert owner.post("/api/logout",json={}).status_code == 403
    owner.headers["X-CSRF"] = csrf
    assert owner.post("/api/logout",json={}).is_success
    assert owner.get("/api/me").status_code == 401


def test_registration_and_recovery(client,monkeypatch):
    inbox = []
    monkeypatch.setattr("app.security.accounts.mail",lambda e,s,b: inbox.append(b.split()[-1]))
    user = dict(name="Tester",email="test@example.org",password=PASSWORD,invite=client.invite)
    assert client.post("/api/auth/register",json={**user,"role":"Admin"}).status_code == 422
    assert client.post("/api/auth/register",json=user).is_success
    assert client.post("/api/auth/verify",json={**user,"code":inbox[-1]}).is_success
    assert client.post("/api/auth/forgot",json=user).is_success
    user.update(code=inbox[-1],password=PASSWORD+"2")
    assert client.post("/api/auth/reset",json=user).is_success
    login(client,user["email"],user["password"])
    assert client.get("/api/me").json()["role"] == "Employee"
    assert client.get("/api/data/salaries").status_code == 403
    assert client.post("/api/chat",json={"question":"monthly profit"}).status_code == 403


@pytest.mark.parametrize("kind,fields",[
    ("employees",dict(joined="2025-01-01")),
    ("products",dict(cost=3,price=5,minimum=1)),
    ("customers",dict(phone="12345")),
])
def test_crud(owner,kind,fields):
    url = "/api/data/"+kind
    assert owner.post(url,json=dict(name="First",**fields)).is_success
    assert owner.post(url+"?key=1",json=dict(name="Second",**fields)).is_success
    assert owner.get(url).json()[0]["name"] == "Second"
    assert owner.post(f"/api/action/{kind}/1/Archive",json={}).is_success
    assert owner.get(url).json()[0]["archived"]


def cart(qty=2):
    return dict(customer=1,request_id=str(uuid4()),items=[dict(product=1,qty=qty)],
                discount=10,paid=100,method="UPI")


def test_invoice_and_stock(catalog):
    company = catalog.get("/api/me").json()["company"]
    company["tax"] = 10
    assert catalog.post("/api/company",json=company).is_success
    payload = cart()
    result = catalog.post("/api/orders",json=payload)
    assert result.is_success,result.text
    assert Decimal(str(result.json()["total"])) == 209
    assert catalog.post("/api/orders",json=payload).json()["id"] == 1
    assert catalog.get("/api/data/products").json()[0]["stock"] == 3
    assert catalog.get("/api/invoice/1").content.startswith(b"%PDF")
    today = catalog.get("/api/me").json()["today"]
    stats = catalog.get(f"/api/dashboard?start={today}&end={today}").json()["stats"]
    assert float(stats["Net profit"]) == 110
    assert catalog.post("/api/orders/1/pay",json=dict(amount=109,method="Cash")).is_success
    assert catalog.post("/api/orders/1/return?reason=Returned",json={}).is_success
    assert catalog.post("/api/orders/1/return?reason=Returned",json={}).status_code == 409
    assert catalog.get("/api/data/products").json()[0]["stock"] == 5
    assert float(catalog.get("/api/data/refunds").json()[0]["amount"]) == 209


def test_rollback(catalog):
    assert catalog.post("/api/orders",json=cart(6)).status_code == 409
    assert catalog.post("/api/orders",json=cart(-1)).status_code == 422
    payload = cart()
    payload["items"].append(dict(product=999,qty=1))
    assert catalog.post("/api/orders",json=payload).status_code == 409
    assert catalog.get("/api/data/orders").json() == []
    assert catalog.get("/api/data/products").json()[0]["stock"] == 5


def test_isolation(catalog):
    with Session.begin() as db:
        bootstrap(db,"Other","other@example.org",PASSWORD)
    login(catalog,"other@example.org")
    assert catalog.get("/api/data/products").json() == []
    assert catalog.post("/api/stock/1",json=dict(delta=2,reason="Review")).status_code == 409


def test_upload(catalog):
    r = catalog.post("/api/photo/products/1",files={"file":("bad.jpg",b"No image")})
    assert r.status_code == 422


@pytest.mark.parametrize("fmt",["csv","xlsx","pdf","html"])
def test_reports(catalog,fmt):
    r = catalog.get("/api/reports/products/"+fmt+"?start=2020-01-01&end=2030-01-01")
    assert r.is_success and r.content


def test_prediction():
    points = [(date(2024,i,1),i*100) for i in range(1,13)]
    result = train(points,date(2025,1,1))
    assert result["model"]["MAE"] < result["baseline"]["MAE"]
    assert result["next_month"] > 1200
    assert "warning" in train([],date.today())


def test_provider_failure(monkeypatch):
    import httpx
    def fail(*args,**kwargs):
        raise httpx.ConnectError("offline")
    monkeypatch.setenv("PROVIDER","ollama")
    monkeypatch.setattr(httpx,"post",fail)
    assert "unavailable" in provider("help","en")


def test_pages(owner):
    from app.main import pages
    assert len(pages)==11
    for path in pages:
        assert owner.get("/"+path).status_code==200
