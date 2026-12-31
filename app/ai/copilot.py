import io
import os
import re
import json
from collections import Counter
from typing import Literal
import httpx
from pydantic import BaseModel, Field
from fastapi import APIRouter, UploadFile, Form
from app.ml.forecast import forecast
from app.services.metrics import *

router = APIRouter(prefix="/api")


def get_total_sales(c):
    return summary(c, c.today(), c.today())["Sales"]


def generate_business_report(c):
    return summary(c, c.today().replace(day=1), c.today())


def get_monthly_profit(c):
    return generate_business_report(c)["Net profit"]


def get_low_stock_products(c):
    return [{"product": p.name, "units": p.stock, "threshold": p.minimum} for p in low(c)]


def get_top_customers(c):
    totals = Counter()
    for o in active(c):
        totals[o.customer] += o.subtotal-o.discount
    return [{"customer": c.get(Customer,k).name, "sales": v} for k,v in totals.most_common(10)]


def get_expense_summary(c):
    totals = Counter()
    for e in c.query(Expense).filter_by(reversed=False):
        if c.today().replace(day=1) <= e.day <= c.today():
            totals[e.category] += e.amount
    return {"expenses": dict(totals), "review_largest_category": totals.most_common(1)}


def get_sales_forecast(c):
    return forecast(c, "sales")


def get_employee_attendance(c):
    return [dict(employee=a.employee, checkout=a.checkout)
            for a in c.query(Attendance).filter_by(day=c.today())]


def get_pending_payments(c):
    return [{"customer": c.get(Customer,o.customer).name, "order": o.id, "due": o.total-o.paid}
            for o in active(c) if o.total > o.paid]


def get_product_performance(c):
    totals = Counter()
    valid = {o.id for o in active(c)}
    for item in c.query(OrderItem):
        if item.sale in valid:
            totals[item.description] += item.qty
    return [{"product": k, "units": v} for k,v in totals.most_common(10)]


TOOLS = [
    ("analytics", get_sales_forecast, "predict|forecast|अंदाज|भविष्य"),
    ("dashboard", compare_sales_periods, "compare|last month|तुलना"),
    ("inventory", get_low_stock_products, "stock|inventory|साठा|स्टॉक"),
    ("sales customers", get_pending_payments, "pending|due|बाकी|उधार"),
    ("customers sales", get_top_customers, "customer|ग्राहक"),
    ("sales", get_product_performance, "product|highest|उत्पादन"),
    ("finance", get_expense_summary, "expense|reduce|खर्च"),
    ("employees", get_employee_attendance, "attendance|हजेरी|उपस्थिति"),
    ("dashboard", get_monthly_profit, "profit|नफा|लाभ|मुनाफा"),
    ("dashboard", generate_business_report, "month|report|performance|अहवाल|महिन|महीन"),
    ("sales", get_total_sales, "sales|revenue|विक्री|बिक्री"),
]


def local_answer(c, question, language):
    for rights, tool, pattern in TOOLS:
        if re.search(pattern, question.lower()):
            for right in rights.split():
                c.allow(right)
            heading = {"en": "Business data", "mr": "व्यवसायाची माहिती", "hi": "कारोबार की जानकारी"}
            value = tool(c)
            return heading[language] + " • " + tool.__name__ + "\n" + json.dumps(
                value, ensure_ascii=False, indent=2, default=str)
    if "employee" in question.lower():
        return "Employees → Employees → Add. Create a department first if needed."
    return None


def provider(question, language):
    mode = os.getenv("PROVIDER", "local")
    prompt = f"Answer in {language}. General help only. No access to company data. " + question
    try:
        if mode == "gemini" and os.getenv("GEMINI_API_KEY"):
            model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
            response = httpx.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
                json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=25)
            return response.raise_for_status().json()["candidates"][0]["content"]["parts"][0]["text"]
        if mode == "ollama":
            response = httpx.post("http://127.0.0.1:11434/api/generate",
                                  json={"model": os.getenv("OLLAMA_MODEL","llama3.2"),
                                        "prompt": prompt, "stream": False}, timeout=45)
            return response.raise_for_status().json()["response"]
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
        return "Provider unavailable. Local business questions still work."
    return "Local mode supports business queries. General answers require a configured provider."


class Ask(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    chat: int = 0
    language: Literal["en", "mr", "hi"] = "en"
    external: bool = False


def owned(c, key):
    c.allow("copilot")
    row = c.get(Conversation, key)
    require(row.user == c.user.id)
    return row


@router.get("/chat")
def history(c: Context = Depends(current, scope="function")):
    c.allow("copilot")
    return [{"id": chat.id, "title": chat.title,
             "messages": [{"question": m.question, "answer": m.answer}
                          for m in c.query(Message).filter_by(chat=chat.id).order_by(Message.id)]}
            for chat in c.query(Conversation).filter_by(user=c.user.id).order_by(Conversation.id.desc())]


@router.post("/chat")
def ask(data: Ask, c: Context = Depends(current, scope="function")):
    c.allow("copilot")
    chat = owned(c,data.chat) if data.chat else c.add(
        Conversation, user=c.user.id, title=data.question[:80])
    answer = local_answer(c, data.question, data.language)
    if answer is None:
        answer = provider(data.question, data.language) if data.external else (
            "No matching local tool. Try today's sales, monthly profit, stock or pending payments.")
    c.add(Message, chat=chat.id, question=data.question, answer=answer)
    return {"id": chat.id, "answer": answer}


@router.post("/chat/{key}")
def edit_chat(key: int, title: str = "", c: Context = Depends(current, scope="function")):
    chat = owned(c,key)
    if title.strip():
        chat.title = title[:120]
    else:
        c.query(Message).filter_by(chat=key).delete()
        c.db.delete(chat)
    return {"ok": True}


@router.post("/document")
def document(file: UploadFile, question: str = Form(max_length=300), c: Context = Depends(current, scope="function")):
    from pypdf import PdfReader
    c.allow("copilot")
    raw = file.file.read(2000001)
    require(len(raw) <= 2000000, "Max 2 MB", 413)
    try:
        if file.filename.lower().endswith(".pdf") and raw.startswith(b"%PDF"):
            pdf = PdfReader(io.BytesIO(raw))
            body = "\n".join(page.extract_text()[:15000] for page in pdf.pages[:20])
        elif file.filename.lower().endswith(".csv"):
            body = raw.decode("utf-8-sig")
        else:
            raise ValueError()
    except Exception:
        raise HTTPException(422, "Unsupported or damaged document")
    words = set(question.lower().split())
    lines = [line[:500] for line in body.splitlines() if words.intersection(line.lower().split())]
    lines.sort(key=lambda s: len(words.intersection(s.lower().split())), reverse=True)
    return {"matching_excerpts": lines[:10], "lines": len(body.splitlines())}
