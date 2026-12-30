import tempfile
import os
from pathlib import Path
from unittest.mock import patch
import pytest

sandbox = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = "sqlite:///" + (Path(sandbox.name)/"test.db").as_posix()
os.environ["PRODUCTION"] = "0"
os.environ["PROVIDER"] = "local"

from app.main import app, limits
from app.models import Base
from app.database import Session, engine
from app.security.accounts import bootstrap
from fastapi.testclient import TestClient

PASSWORD = "Example-password-for-tests-only"


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    limits.clear()
    with Session.begin() as db:
        code = bootstrap(db, "Test", "owner@example.org", PASSWORD)
    with TestClient(app) as client:
        client.invite = code
        yield client


@pytest.fixture
def owner(client):
    login(client)
    return client


def login(client,email="owner@example.org",password=PASSWORD):
    response = client.post("/api/auth/login",json=dict(email=email,password=password))
    assert response.status_code == 200, response.text
    client.headers["X-CSRF"] = client.get("/api/me").json()["csrf"]


@pytest.fixture
def catalog(owner):
    product = owner.post("/api/data/products", json=dict(
        name="Notebook", price="100", cost="40", minimum=2))
    assert product.status_code == 200, product.text
    customer = owner.post("/api/data/customers",json={"name":"Shop"})
    assert customer.status_code == 200, customer.text
    assert owner.post("/api/stock/1",json={"delta":5,"reason":"Opening"}).is_success
    return owner
