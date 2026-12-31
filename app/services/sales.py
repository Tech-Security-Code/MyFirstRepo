from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal, Annotated
from uuid import UUID, uuid4
from fastapi import APIRouter
from pydantic import BaseModel, Field, PositiveInt, ConfigDict
from sqlalchemy import update
from app.dependencies import *

router = APIRouter(prefix="/api")
Money = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
Method = Literal["Cash", "UPI", "Card"]


def cents(value):
    return Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class Line(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product: PositiveInt
    qty: int = Field(gt=0, le=100000)


class Cart(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    customer: PositiveInt
    items: list[Line] = Field(min_length=1, max_length=100)
    discount: Money = Decimal(0)
    paid: Money = Decimal(0)
    method: Method = "Cash"


class Movement(BaseModel):
    delta: int = Field(ge=-1000000, le=1000000)
    reason: str = Field(min_length=1, max_length=120)


def move(c, pid, delta, reason, restore=False):
    require(delta != 0, "Quantity cannot be zero", 422)
    # The stock condition is checked on the database write, even with concurrent buyers.
    stmt = update(Product).where(Product.org == c.org, Product.id == pid,
                                 Product.stock + delta >= 0,
                                 Product.stock + delta <= 1000000000)
    if not restore:
        stmt = stmt.where(Product.archived.is_(False))
    changed = c.db.execute(stmt.values(stock=Product.stock + delta))
    require(changed.rowcount == 1, "Insufficient stock or unavailable product", 409)
    c.add(StockMovement, product=pid, delta=delta, reason=reason)
    product = c.get(Product, pid)
    c.db.refresh(product)
    if product.stock <= product.minimum:
        c.notify(f"Low stock: {product.name} ({product.stock})", "inventory")
    return product


@router.post("/stock/{pid}")
def stock(pid: int, data: Movement, c: Context = Depends(current, scope="function")):
    c.allow("inventory")
    require(c.role.title != "Employee")
    product = move(c, pid, data.delta, data.reason)
    c.audit(f"Stock {pid}: {data.delta} {data.reason}")
    return {"stock": product.stock}


@router.post("/orders")
def checkout(data: Cart, c: Context = Depends(current, scope="function")):
    c.allow("sales")
    key = str(data.request_id)
    existing = c.query(Order).filter_by(request_id=key).first()
    if existing:
        return {"id": existing.id, "total": existing.total}
    require(not c.get(Customer, data.customer).archived, "Customer archived", 409)
    sale = c.add(Order, customer=data.customer, request_id=key, status="Open")
    quantities = Counter()
    for item in data.items:
        quantities[item.product] += item.qty
    subtotal = cost = Decimal(0)
    for pid, qty in sorted(quantities.items()):
        p = move(c, pid, -qty, f"Order {sale.id}")
        c.add(OrderItem, sale=sale.id, product=pid, description=p.name,
              qty=qty, price=p.price, cost=p.cost)
        subtotal += p.price * qty
        cost += p.cost * qty
    require(data.discount <= subtotal, "Discount exceeds subtotal", 422)
    taxable = subtotal - data.discount
    tax = cents(taxable * Decimal(str(c.company.get("tax", 0))) / 100)
    require(data.paid <= taxable + tax, "Overpayment", 422)
    sale.subtotal, sale.discount, sale.tax = subtotal, data.discount, tax
    sale.cost, sale.total, sale.paid = cost, taxable + tax, data.paid
    if sale.paid == sale.total:
        sale.status = "Paid"
    if data.paid:
        c.add(Payment, sale=sale.id, method=data.method, amount=data.paid)
    c.add(Invoice, sale=sale.id, number="NX-" + uuid4().hex[:16].upper())
    c.notify(f"Order #{sale.id} • {sale.total} • Due {sale.total-sale.paid}", "sales")
    c.audit(f"Created order {sale.id}")
    return {"id": sale.id, "total": sale.total}


class Receipt(BaseModel):
    amount: Money
    method: Method


@router.post("/orders/{key}/pay")
def payment(key: int, data: Receipt, c: Context = Depends(current, scope="function")):
    c.allow("sales")
    require(data.amount > 0, "Enter a positive amount", 422)
    change = c.db.execute(update(Order).where(
        Order.org == c.org, Order.id == key, Order.status == "Open",
        Order.paid + data.amount <= Order.total
    ).values(paid=Order.paid + data.amount))
    require(change.rowcount == 1, "Check balance", 409)
    order = c.get(Order, key)
    if order.paid == order.total:
        order.status = "Paid"
    c.add(Payment, sale=key, amount=data.amount, method=data.method)
    c.audit(f"Payment {data.amount} order {key}")
    return {"due": order.total - order.paid}


@router.post("/orders/{key}/return")
def reverse(key: int, reason: Literal["Cancelled", "Returned"], c: Context = Depends(current, scope="function")):
    c.allow("sales")
    require(c.role.title != "Employee")
    changed = c.db.execute(update(Order).where(
        Order.org == c.org, Order.id == key, Order.status.in_(["Open", "Paid"])
    ).values(status=reason))
    require(changed.rowcount == 1, "Cannot reverse order", 409)
    order = c.get(Order, key)
    for line in c.query(OrderItem).filter_by(sale=key).order_by(OrderItem.product):
        move(c, line.product, line.qty, f"{reason} #{key}", restore=True)
    c.add(Refund, sale=key, amount=order.paid, reason=reason)
    c.audit(f"{reason} order {key} refund {order.paid}")
    return {"refund_recorded": order.paid}
