from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, Text, Boolean, Date, DateTime, Numeric,
    ForeignKey, UniqueConstraint, CheckConstraint, JSON
)
from sqlalchemy.orm import DeclarativeBase


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    id = Column(Integer, primary_key=True)
    created = Column(DateTime, default=now, nullable=False, index=True)


class Tenant(Base):
    __abstract__ = True
    org = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)


class Organization(Base):
    __tablename__ = "organizations"
    name = Column(String(500), nullable=False, default="")
    code = Column(String(500), nullable=False, default="")
    __table_args__ = (
        UniqueConstraint("code"),
    )


class Setting(Tenant):
    __tablename__ = "settings"
    key = Column(String(500), nullable=False, default="")
    value = Column(JSON, default=dict)
    __table_args__ = (
        UniqueConstraint("org", "key"),
    )


class User(Tenant):
    __tablename__ = "users"
    email = Column(String(500), nullable=False, default="")
    name = Column(String(500), nullable=False, default="")
    password = Column(String(500), nullable=False, default="")
    active = Column(Boolean, nullable=False, default=False)
    verified = Column(Boolean, nullable=False, default=False)
    otp = Column(String(500), nullable=False, default="")
    failures = Column(Integer, nullable=False, default=0)
    locked = Column(DateTime)
    preferences = Column(JSON, default=dict)
    __table_args__ = (
        UniqueConstraint("email"),
    )


class Role(Tenant):
    __tablename__ = "roles"
    title = Column(String(500), nullable=False, default="")
    __table_args__ = (
        UniqueConstraint("org", "title"),
    )


class Permission(Tenant):
    __tablename__ = "permissions"
    role = Column(Integer, ForeignKey("roles.id"), index=True, nullable=False)
    action = Column(String(500), nullable=False, default="")
    __table_args__ = (
        UniqueConstraint("role", "action"),
    )


class UserRole(Tenant):
    __tablename__ = "user_roles"
    user = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    role = Column(Integer, ForeignKey("roles.id"), index=True, nullable=False)
    __table_args__ = (
        UniqueConstraint("user"),
    )


class UserSession(Tenant):
    __tablename__ = "sessions"
    user = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    token = Column(String(500), nullable=False, default="")
    csrf = Column(String(500), nullable=False, default="")
    expires = Column(DateTime)
    device = Column(String(500), nullable=False, default="")
    __table_args__ = (
        UniqueConstraint("token"),
    )


class ResetToken(Tenant):
    __tablename__ = "reset_tokens"
    user = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    purpose = Column(String(500), nullable=False, default="")
    digest = Column(String(500), nullable=False, default="")
    expires = Column(DateTime)
    attempts = Column(Integer, nullable=False, default=0)


class Department(Tenant):
    __tablename__ = "departments"
    name = Column(String(500), nullable=False, default="")
    archived = Column(Boolean, nullable=False, default=False)


class Employee(Tenant):
    __tablename__ = "employees"
    name = Column(String(500), nullable=False, default="")
    archived = Column(Boolean, nullable=False, default=False)
    photo = Column(Text, default="")
    department = Column(Integer, ForeignKey("departments.id"), index=True, nullable=True)
    designation = Column(String(500), nullable=False, default="")
    joined = Column(Date, nullable=False, index=True)
    phone = Column(String(500), nullable=False, default="")
    email = Column(String(500), nullable=False, default="")


class Salary(Tenant):
    __tablename__ = "salaries"
    employee = Column(Integer, ForeignKey("employees.id"), index=True, nullable=False)
    amount = Column(Numeric(16, 2), nullable=False, default=0)


class Attendance(Tenant):
    __tablename__ = "attendance"
    employee = Column(Integer, ForeignKey("employees.id"), index=True, nullable=False)
    day = Column(Date, nullable=False, index=True)
    checkout = Column(DateTime)
    __table_args__ = (
        UniqueConstraint("employee", "day"),
    )


class LeaveRequest(Tenant):
    __tablename__ = "leave_requests"
    employee = Column(Integer, ForeignKey("employees.id"), index=True, nullable=False)
    start = Column(Date, nullable=False, index=True)
    end = Column(Date, nullable=False, index=True)
    reason = Column(String(500), nullable=False, default="")
    status = Column(String(500), nullable=False, default="")


class Category(Tenant):
    __tablename__ = "categories"
    name = Column(String(500), nullable=False, default="")
    archived = Column(Boolean, nullable=False, default=False)


class Supplier(Tenant):
    __tablename__ = "suppliers"
    name = Column(String(500), nullable=False, default="")
    archived = Column(Boolean, nullable=False, default=False)
    phone = Column(String(500), nullable=False, default="")


class Product(Tenant):
    __tablename__ = "products"
    name = Column(String(500), nullable=False, default="")
    archived = Column(Boolean, nullable=False, default=False)
    photo = Column(Text, default="")
    category = Column(Integer, ForeignKey("categories.id"), index=True, nullable=True)
    supplier = Column(Integer, ForeignKey("suppliers.id"), index=True, nullable=True)
    sku = Column(String(500), nullable=False, default="")
    cost = Column(Numeric(16, 2), nullable=False, default=0)
    price = Column(Numeric(16, 2), nullable=False, default=0)
    stock = Column(Integer, nullable=False, default=0)
    minimum = Column(Integer, nullable=False, default=0)
    __table_args__ = (
        UniqueConstraint("org", "sku"),
        CheckConstraint("stock>=0 AND cost>=0 AND price>=0"),
    )


class StockMovement(Tenant):
    __tablename__ = "movements"
    product = Column(Integer, ForeignKey("products.id"), index=True, nullable=False)
    delta = Column(Integer, nullable=False, default=0)
    reason = Column(String(500), nullable=False, default="")


class Customer(Tenant):
    __tablename__ = "customers"
    name = Column(String(500), nullable=False, default="")
    archived = Column(Boolean, nullable=False, default=False)
    phone = Column(String(500), nullable=False, default="")
    email = Column(String(500), nullable=False, default="")
    address = Column(String(500), nullable=False, default="")
    notes = Column(Text, default="")


class Order(Tenant):
    __tablename__ = "orders"
    customer = Column(Integer, ForeignKey("customers.id"), index=True, nullable=False)
    request_id = Column(String(500), nullable=False, default="")
    subtotal = Column(Numeric(16, 2), nullable=False, default=0)
    discount = Column(Numeric(16, 2), nullable=False, default=0)
    tax = Column(Numeric(16, 2), nullable=False, default=0)
    total = Column(Numeric(16, 2), nullable=False, default=0)
    cost = Column(Numeric(16, 2), nullable=False, default=0)
    paid = Column(Numeric(16, 2), nullable=False, default=0)
    status = Column(String(500), nullable=False, default="")
    __table_args__ = (
        UniqueConstraint("org", "request_id"),
        CheckConstraint("paid>=0 AND paid<=total AND total>=0"),
    )


class OrderItem(Tenant):
    __tablename__ = "items"
    sale = Column(Integer, ForeignKey("orders.id"), index=True, nullable=False)
    product = Column(Integer, ForeignKey("products.id"), index=True, nullable=False)
    description = Column(String(500), nullable=False, default="")
    qty = Column(Integer, nullable=False, default=0)
    price = Column(Numeric(16, 2), nullable=False, default=0)
    cost = Column(Numeric(16, 2), nullable=False, default=0)
    __table_args__ = (
        CheckConstraint("qty>0"),
    )


class Invoice(Tenant):
    __tablename__ = "invoices"
    sale = Column(Integer, ForeignKey("orders.id"), index=True, nullable=False)
    number = Column(String(500), nullable=False, default="")
    __table_args__ = (
        UniqueConstraint("sale"),
        UniqueConstraint("number"),
    )


class Payment(Tenant):
    __tablename__ = "payments"
    sale = Column(Integer, ForeignKey("orders.id"), index=True, nullable=False)
    method = Column(String(500), nullable=False, default="")
    amount = Column(Numeric(16, 2), nullable=False, default=0)


class Refund(Tenant):
    __tablename__ = "refunds"
    sale = Column(Integer, ForeignKey("orders.id"), index=True, nullable=False)
    amount = Column(Numeric(16, 2), nullable=False, default=0)
    reason = Column(String(500), nullable=False, default="")
    __table_args__ = (
        UniqueConstraint("sale"),
    )


class Income(Tenant):
    __tablename__ = "income"
    category = Column(String(500), nullable=False, default="")
    amount = Column(Numeric(16, 2), nullable=False, default=0)
    day = Column(Date, nullable=False, index=True)
    reversed = Column(Boolean, nullable=False, default=False)
    notes = Column(String(500), nullable=False, default="")


class Expense(Tenant):
    __tablename__ = "expenses"
    category = Column(String(500), nullable=False, default="")
    amount = Column(Numeric(16, 2), nullable=False, default=0)
    day = Column(Date, nullable=False, index=True)
    reversed = Column(Boolean, nullable=False, default=False)
    notes = Column(String(500), nullable=False, default="")
    recurring = Column(Boolean, nullable=False, default=False)
    source = Column(Integer, ForeignKey("expenses.id"), index=True, nullable=True)
    __table_args__ = (
        UniqueConstraint("source", "day"),
    )


class Budget(Tenant):
    __tablename__ = "budgets"
    month = Column(Date, nullable=False, index=True)
    amount = Column(Numeric(16, 2), nullable=False, default=0)
    __table_args__ = (
        UniqueConstraint("org", "month"),
    )


class Notification(Tenant):
    __tablename__ = "notifications"
    user = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    message = Column(String(500), nullable=False, default="")
    seen = Column(Boolean, nullable=False, default=False)


class Conversation(Tenant):
    __tablename__ = "conversations"
    user = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    title = Column(String(500), nullable=False, default="")


class Message(Tenant):
    __tablename__ = "messages"
    chat = Column(Integer, ForeignKey("conversations.id"), index=True, nullable=False)
    question = Column(Text, default="")
    answer = Column(Text, default="")


class Prediction(Tenant):
    __tablename__ = "predictions"
    metric = Column(String(500), nullable=False, default="")
    result = Column(JSON, default=dict)


class AuditLog(Tenant):
    __tablename__ = "audit"
    user = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    action = Column(String(500), nullable=False, default="")
