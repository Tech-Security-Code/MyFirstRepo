"""Seed a separate synthetic business with 18 months of orders."""
import os
from pathlib import Path
import random
from datetime import datetime, timedelta
from decimal import Decimal
from getpass import getpass
from uuid import uuid4


def main():
    if Path("private/demo.db").exists():
        raise SystemExit("Demo already exists. It has not been modified.")
    os.environ["DATABASE_URL"] = "sqlite:///private/demo.db"
    from app.database import Session, engine
    from app.models import (Base, User, Order, OrderItem, Customer, Product,
                            Expense, Payment, Invoice, StockMovement)
    from app.security.accounts import bootstrap
    from app.dependencies import Context
    password = getpass("Password for demo@example.org (12+ characters): ")
    if len(password)<12:
        raise SystemExit("Password too short")
    from alembic import command
    from alembic.config import Config
    command.upgrade(Config("alembic.ini"),"head")
    rng = random.Random(113)
    with Session.begin() as db:
        bootstrap(db,"Synthetic demo","demo@example.org",password)
        c = Context(db,db.query(User).one())
        products = []
        for i,name in enumerate(["Notebook","Fountain pen","Desk lamp","Paper pack","Planner"]):
            price = Decimal(50+i*80)
            product = c.add(Product,name=name,price=price,cost=price*Decimal("0.6"),
                            sku=f"DEMO-{i}",stock=2000,minimum=100)
            products.append(product)
            c.add(StockMovement,product=product.id,delta=2000,reason="Opening balance")
        customers = [c.add(Customer,name=f"Demo customer {i+1}") for i in range(24)]
        month = datetime.now().replace(day=1,hour=10)
        for age in range(1,19):
            month = (month-timedelta(days=1)).replace(day=1)
            c.add(Expense,category="Operations",amount=1000+rng.randrange(900),day=month.date())
            for _ in range(40-age):
                when = month+timedelta(days=rng.randrange(27))
                p = rng.choice(products)
                qty = rng.randint(1,5)
                total = p.price*qty
                paid = total if rng.random()>.12 else Decimal(0)
                order = c.add(Order,customer=rng.choice(customers).id,created=when,
                              request_id=str(uuid4()),status="Paid" if paid else "Open",
                              subtotal=total,total=total,paid=paid,cost=p.cost*qty)
                c.add(OrderItem,sale=order.id,product=p.id,description=p.name,created=when,
                      price=p.price,cost=p.cost,qty=qty)
                c.add(Invoice,sale=order.id,number=f"DEMO-{order.id}",created=when)
                if paid:
                    c.add(Payment,sale=order.id,amount=paid,method="Cash",created=when)
                p.stock -= qty
                c.add(StockMovement,product=p.id,delta=-qty,created=when,reason=f"Order {order.id}")
    print("Demo database ready. Set DATABASE_URL=sqlite:///private/demo.db to view it.")


if __name__=="__main__":
    main()
