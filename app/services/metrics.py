from collections import Counter
from datetime import date, timedelta
from fastapi import APIRouter
from app.dependencies import *

router = APIRouter(prefix="/api")


def local(c, row):
    return row.created.replace(tzinfo=timezone.utc).astimezone(c.zone).date()


def active(c):
    return c.query(Order).filter(Order.status.in_(["Paid", "Open"]))


def summary(c, start, end):
    require(start <= end, "Invalid date range", 422)
    orders = [o for o in active(c) if start <= local(c, o) <= end]
    revenue = sum(o.subtotal-o.discount for o in orders)
    cost = sum(o.cost for o in orders)
    expenses = c.query(Expense).filter(Expense.day.between(start, end), Expense.reversed.is_(False))
    income = c.query(Income).filter(Income.day.between(start, end), Income.reversed.is_(False))
    spent = sum(e.amount for e in expenses)
    extra = sum(i.amount for i in income)
    cash = sum(p.amount for p in c.query(Payment) if start <= local(c,p) <= end)
    returned = sum(r.amount for r in c.query(Refund) if start <= local(c,r) <= end)
    return {
        "Sales": revenue, "Other income": extra, "Revenue": revenue + extra,
        "Expenses": spent, "Cost of goods": cost, "Gross profit": revenue-cost,
        "Net profit": revenue-cost+extra-spent, "Orders": len(orders),
        "Due": sum(o.total-o.paid for o in orders),
        "Cash flow": cash-returned+extra-spent,
    }


def compare_sales_periods(c):
    today = c.today()
    start = today.replace(day=1)
    previous = start-timedelta(days=1)
    this = summary(c, start, today)["Sales"]
    last = summary(c, previous.replace(day=1), previous)["Sales"]
    return {"Month to date": this, "Previous month": last,
            "Growth %": round(100*(this-last)/last, 2) if last else None}


def low(c):
    return c.query(Product).filter(Product.archived.is_(False), Product.stock <= Product.minimum)


@router.get("/dashboard")
def dashboard(start: date, end: date, c: Context = Depends(current, scope="function")):
    c.allow("dashboard")
    stats = summary(c, start, end)
    today = c.today()
    products = c.query(Product).filter_by(archived=False)
    stats.update({
        "Customers": c.query(Customer).filter_by(archived=False).count(),
        "Employees": c.query(Employee).filter_by(archived=False).count(),
        "Products": products.count(), "Low stock": low(c).count(),
        "Inventory value": sum(p.stock*p.cost for p in products),
        "Today sales": summary(c, today, today)["Sales"],
        "Growth %": compare_sales_periods(c)["Growth %"],
    })
    sales, monthly, expense, profit, growth, units = [Counter() for _ in range(6)]
    ids = set()
    for o in active(c):
        day = local(c,o)
        if start <= day <= end:
            ids.add(o.id)
            sales[str(day)] += o.subtotal-o.discount
            monthly[str(day)[:7]] += o.subtotal-o.discount
            profit[str(day)[:7]] += o.subtotal-o.discount-o.cost
    for item in c.query(OrderItem):
        if item.sale in ids:
            units[item.description] += item.qty
    for e in c.query(Expense).filter_by(reversed=False):
        if start <= e.day <= end:
            expense[e.category] += e.amount
            profit[str(e.day)[:7]] -= e.amount
    for i in c.query(Income).filter_by(reversed=False):
        if start <= i.day <= end:
            profit[str(i.day)[:7]] += i.amount
    for customer in c.query(Customer):
        day = local(c,customer)
        if start <= day <= end:
            growth[str(day)[:7]] += 1
    charts = {"Daily revenue": sales, "Monthly sales": monthly, "Expenses": expense,
              "Net profit": profit, "New customers": growth, "Units sold": dict(units.most_common(10))}
    return {"stats": stats, "charts": {k: dict(sorted(v.items())) for k,v in charts.items()},
            "recent": [{"order": o.id, "total": o.total, "status": o.status}
                       for o in c.query(Order).order_by(Order.id.desc()).limit(6)],
            "activity": [a.action for a in c.query(AuditLog).filter_by(user=c.user.id)
                         .order_by(AuditLog.id.desc()).limit(6)]}
