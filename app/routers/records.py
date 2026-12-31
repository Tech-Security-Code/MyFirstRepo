import csv
import io
import base64
from datetime import date
from decimal import Decimal
from uuid import uuid4
from fastapi import APIRouter, UploadFile
from pydantic import EmailStr, TypeAdapter, ValidationError
from PIL import Image, ImageOps
from app.dependencies import *
from app.services.sales import move, Money

router = APIRouter(prefix="/api")
# Only listed fields are accepted. Protected fields such as org never come from JSON.
TABLES = {
    "employees": (Employee, "employees", "name department designation joined phone email"),
    "departments": (Department, "employees", "name"),
    "salaries": (Salary, "salary", "employee amount"),
    "attendance": (Attendance, "employees", "employee"),
    "leave": (LeaveRequest, "employees", "employee start end reason"),
    "products": (Product, "inventory", "name sku category supplier price cost minimum"),
    "categories": (Category, "inventory", "name"),
    "suppliers": (Supplier, "inventory", "name phone"),
    "movements": (StockMovement, "inventory", ""),
    "customers": (Customer, "customers", "name phone email address notes"),
    "orders": (Order, "sales", ""),
    "items": (OrderItem, "sales", ""),
    "payments": (Payment, "sales", ""),
    "refunds": (Refund, "sales", ""),
    "invoices": (Invoice, "sales", ""),
    "expenses": (Expense, "finance", "category day amount notes recurring"),
    "income": (Income, "finance", "category day amount notes"),
    "budgets": (Budget, "finance", "month amount"),
    "sessions": (UserSession, None, ""),
    "audit": (AuditLog, None, ""),
    "users": (User, "roles", ""),
    "roles": (Role, "roles", ""),
    "permissions": (Permission, "roles", ""),
}


def table(c, kind):
    require(kind in TABLES, "Unknown table", 404)
    model, right, fields = TABLES[kind]
    if right:
        c.allow(right)
    return model, fields.split()


def serialize(c, row):
    hidden = {"org", "password", "otp", "token", "csrf", "preferences", "locked", "failures",
              "request_id", "photo"}
    if "dashboard" not in c.rights:
        hidden.add("cost")
    result = {col.name: getattr(row, col.name)
              for col in row.__table__.columns if col.name not in hidden}
    if isinstance(row, User):
        result["role"] = c.query(UserRole).filter_by(user=row.id).one().role
    if isinstance(row, Customer):
        orders = c.query(Order).filter(Order.customer == row.id, Order.status.in_(["Open", "Paid"]))
        spent = sum(o.total for o in orders)
        result.update(spending=spent, due=sum(o.total-o.paid for o in orders),
                      points=int(sum(o.paid for o in orders) // 100))
    if isinstance(row, Order):
        result["due"] = row.total-row.paid if row.status == "Open" else 0
    return result


def records(c, kind):
    model, _ = table(c, kind)
    q = c.query(model)
    if model == UserSession:
        q = q.filter(UserSession.user == c.user.id, UserSession.expires > now())
    if model == AuditLog and "admin" not in c.rights:
        q = q.filter_by(user=c.user.id)
    return [serialize(c, r) for r in q.order_by(model.id.desc())]


@router.get("/data/{kind}")
def read(kind: str, c: Context = Depends(current, scope="function")):
    return records(c, kind)


def clean(c, model, fields, data):
    require(set(data) <= set(fields), "Unexpected fields", 422)
    result = {}
    for field in fields:
        value = data.get(field)
        column = model.__table__.c[field]
        if value is None or value == "":
            if field == "sku":
                value = "NX-" + uuid4().hex[:10].upper()
            elif column.nullable:
                value = None
            elif field in ("email", "phone", "notes", "address", "designation"):
                value = ""
            elif field == "recurring":
                value = False
            else:
                raise HTTPException(422, "Required: " + field)
        try:
            if value is not None:
                if column.foreign_keys:
                    related = {"employee": Employee, "supplier": Supplier,
                               "department": Department, "category": Category}[field]
                    value = int(value)
                    require(not c.get(related, value).archived, "Archived reference", 422)
                elif field in ("price", "amount", "cost"):
                    value = TypeAdapter(Money).validate_python(value)
                elif field == "minimum":
                    value = int(value)
                    require(0 <= value <= 1000000, "Invalid threshold", 422)
                elif field in ("day", "month", "joined", "start", "end"):
                    value = date.fromisoformat(str(value))
                    if field == "month":
                        value = value.replace(day=1)
                elif field == "recurring":
                    value = TypeAdapter(bool).validate_python(value)
                else:
                    value = str(value).strip()
                    require(len(value) <= 450 and (value or field not in
                            ("name", "sku", "reason", "category")), "Invalid " + field, 422)
                    if field == "sku":
                        require(value.isascii() and len(value)<=40, "SKU must be ASCII, max 40", 422)
                    if field == "email" and value:
                        value = str(TypeAdapter(EmailStr).validate_python(value))
        except (ValueError, TypeError, ValidationError):
            raise HTTPException(422, "Invalid " + field)
        result[field] = value
    return result


@router.post("/data/{kind}")
def save(kind: str, data: dict, key: int | None = None, c: Context = Depends(current, scope="function")):
    model, fields = table(c, kind)
    require(fields and (c.role.title != "Employee" or model == Customer))
    values = clean(c, model, fields, data)
    if model == Attendance:
        values["day"] = c.today()
    if model == LeaveRequest:
        require(values["end"] >= values["start"], "Invalid range", 422)
        values["status"] = "Pending"
        c.notify("Leave request for employee " + str(values["employee"]), "employees")
    if key is not None:
        require(model not in (Salary, Attendance, LeaveRequest))
        row = c.get(model, key)
        require(not getattr(row, "reversed", False))
        if model in (Expense, Income):
            c.audit(f"Before edit {kind} {key}: {row.day} {row.category} {row.amount}")
        for field, value in values.items():
            setattr(row, field, value)
    else:
        row = c.add(model, **values)
    c.audit(f"Saved {kind} #{row.id}")
    if model == Expense:
        month = row.day.replace(day=1)
        budget = c.query(Budget).filter_by(month=month).first()
        if budget and sum(e.amount for e in c.query(Expense).filter_by(reversed=False)
                          if e.day.replace(day=1) == month) >= budget.amount:
            c.notify("Budget reached for " + str(month), "finance")
    return serialize(c, row)


@router.post("/action/{kind}/{key}/{action}")
def change(kind: str, key: int, action: str, c: Context = Depends(current, scope="function")):
    model, _ = table(c, kind)
    row = c.get(model, key)
    if model == UserSession and action == "Revoke":
        require(row.user == c.user.id)
        c.db.delete(row)
    elif c.role.title == "Employee":
        raise HTTPException(403, "Access denied")
    elif action == "Archive" and hasattr(row, "archived"):
        row.archived = True
    elif model in (Income, Expense) and action == "Reverse":
        row.reversed = True
    elif model == LeaveRequest and action in ("Approved", "Rejected") and row.status == "Pending":
        row.status = action
    elif model == Attendance and action == "Checkout" and not row.checkout:
        row.checkout = now()
    else:
        raise HTTPException(409, "Invalid action")
    c.audit(f"{action} {kind} #{key}")
    return {"ok": True}


@router.post("/import")
def import_csv(file: UploadFile, c: Context = Depends(current, scope="function")):
    c.allow("inventory")
    require(c.role.title != "Employee")
    raw = file.file.read(1000001)
    require(len(raw) <= 1000000 and file.filename.lower().endswith(".csv"), "CSV up to 1 MB", 422)
    count = 0
    try:
        for item in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
            count += 1
            require(count <= 1000, "Maximum 1000 rows", 422)
            units = int(item.pop("stock", 0))
            require(0 <= units <= 1000000, "Invalid stock", 422)
            product = save("products", item, None, c)
            if units:
                move(c, product["id"], units, "Opening balance")
    except (ValueError, csv.Error, TypeError):
        raise HTTPException(422, "Invalid CSV")
    return {"rows": count}


@router.post("/photo/{kind}/{key}")
def photo(kind: str, key: int, file: UploadFile, c: Context = Depends(current, scope="function")):
    require(kind in ("employees", "products") and c.role.title != "Employee")
    model, _ = table(c, kind)
    row = c.get(model, key)
    raw = file.file.read(2000001)
    require(len(raw) <= 2000000, "Image too large", 413)
    try:
        image = Image.open(io.BytesIO(raw), formats=["JPEG", "PNG"])
        if image.width * image.height > 8000000:
            raise ValueError()
        image.thumbnail((400, 400))
        out = io.BytesIO()
        ImageOps.exif_transpose(image).convert("RGB").save(out, "JPEG")
    except (ValueError, OSError, Image.DecompressionBombError):
        raise HTTPException(422, "Invalid JPEG or PNG")
    row.photo = base64.b64encode(out.getvalue()).decode()
    c.audit(f"Uploaded image {kind} {key}")
    return {"ok": True}


@router.get("/photo/{kind}/{key}")
def view_photo(kind: str, key: int, c: Context = Depends(current, scope="function")):
    from fastapi import Response
    require(kind in ("employees", "products"))
    row = c.get(table(c, kind)[0], key)
    require(row.photo, "No image", 404)
    return Response(base64.b64decode(row.photo), media_type="image/jpeg")
