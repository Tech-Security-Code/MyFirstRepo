import csv
from io import StringIO, BytesIO
from html import escape
from fastapi import Response
from fastapi.encoders import jsonable_encoder
from openpyxl import Workbook
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4, landscape
from reportlab.graphics.barcode import code128
from app.routers.records import records
from app.services.metrics import *

router = APIRouter(prefix="/api")


def safe(value):
    text = "" if value is None else str(value)
    if isinstance(value,str) and text.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


def download(kind, fmt, rows):
    keys = list(dict.fromkeys(k for r in rows for k in r))
    data = [keys] + [[safe(r.get(k)) for k in keys] for r in rows]
    out = BytesIO()
    if fmt == "csv":
        buf = StringIO()
        csv.writer(buf).writerows(data)
        out.write(buf.getvalue().encode("utf-8-sig"))
    elif fmt == "xlsx":
        book = Workbook()
        for row in data:
            book.active.append(row)
        book.active.freeze_panes = "A2"
        book.save(out)
    elif fmt == "html":
        table_html = "".join("<tr>"+"".join("<td>"+escape(v)+"</td>" for v in row)+"</tr>"
                             for row in data)
        return Response("<meta charset=utf-8><h1>"+escape(kind)+"</h1><table border=1>"+
                        table_html+"</table>", media_type="text/html")
    elif fmt == "pdf":
        from textwrap import wrap
        pdf = Canvas(out, pagesize=landscape(A4))
        y = 550
        pdf.drawString(35,y,"NEXORA AI   /   "+kind)
        for row in data[1:]:
            for line in wrap("   |   ".join(f"{k}: {v}" for k,v in zip(keys,row) if v), 117):
                y -= 15
                if y < 38:
                    pdf.showPage()
                    y = 550
                pdf.setFont("Helvetica",10)
                pdf.drawString(35,y,line)
            y -= 12
        pdf.save()
    else:
        raise HTTPException(422, "Unsupported format")
    return Response(out.getvalue(), media_type="application/pdf" if fmt=="pdf" else
                    "application/octet-stream", headers={
                        "Content-Disposition": f'attachment; filename="Nexora-{kind}.{fmt}"'})


@router.get("/reports/{kind}/{fmt}")
def report(kind: str, fmt: str, start: date, end: date, c: Context = Depends(current, scope="function")):
    require(start <= end, "Invalid period", 422)
    if kind in ("summary","comparison"):
        c.allow("dashboard")
        rows = [summary(c,start,end) if kind=="summary" else compare_sales_periods(c)]
    elif kind == "pending":
        c.allow("sales")
        rows = [r for r in records(c,"orders") if r["status"]=="Open"]
    else:
        rows = records(c,kind)
        if kind in ("orders","payments","refunds","attendance","expenses","income","movements"):
            rows = [r for r in rows if start <= (r.get("day") or
                    r["created"].replace(tzinfo=timezone.utc).astimezone(c.zone).date()) <= end]
    return download(kind,fmt,rows)


@router.get("/invoice/{key}")
def invoice(key: int, c: Context = Depends(current, scope="function")):
    c.allow("sales")
    o = c.get(Order,key)
    inv = c.query(Invoice).filter_by(sale=key).one()
    rows = [{"company": c.company.get("name"), "invoice": inv.number,
             "issued": inv.created, "customer": c.get(Customer,o.customer).name}]
    rows.extend({"product": i.description, "qty": i.qty, "price": i.price,
                 "line": i.price*i.qty} for i in c.query(OrderItem).filter_by(sale=key))
    rows.append({"subtotal": o.subtotal, "discount": o.discount, "tax": o.tax,
                 "total": o.total, "paid": o.paid, "status": o.status})
    return download(inv.number,"pdf",rows)


@router.get("/salary/{key}")
def slip(key: int, c: Context = Depends(current, scope="function")):
    c.allow("salary")
    s = c.get(Salary,key)
    return download("salary","pdf",[{"employee": c.get(Employee,s.employee).name,
                    "recorded": s.created, "gross": s.amount, "company": c.company["name"]}])


@router.get("/barcode/{key}")
def barcode(key: int, c: Context = Depends(current, scope="function")):
    c.allow("inventory")
    sku = c.get(Product,key).sku
    require(sku.isascii() and len(sku)<=40, "Use an ASCII SKU up to 40 characters", 422)
    buf = BytesIO()
    pdf = Canvas(buf)
    code128.Code128(sku,barHeight=45,humanReadable=True).drawOn(pdf,30,750)
    pdf.save()
    return Response(buf.getvalue(), media_type="application/pdf")
