"""Invoice PDF generation for confirmed orders (ReportLab)."""
import argparse
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from sqlalchemy import select

from automation.joblog import JobLogger, report_dir

VAT = 0.19


def amounts(order):
    gross = round(sum(ln.qty * ln.unit_price for ln in order.lines), 2)
    net = round(gross / (1 + VAT), 2)
    return {"net": net, "vat": round(gross - net, 2), "gross": gross}


def render_invoice(order, out_dir):
    path = Path(out_dir) / f"invoice_{order.id:05d}.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    c.setTitle(f"Invoice {order.id}")
    y = 800
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, f"Invoice INV-{order.id:05d}  (synthetic demo)")
    c.setFont("Helvetica", 10)
    cust = order.customer
    for text in (cust.name, cust.street, f"{cust.zip} {cust.city} {cust.country}", ""):
        y -= 16
        c.drawString(50, y, text)
    for ln in order.lines:
        y -= 16
        c.drawString(50, y, f"{ln.qty} x {ln.variant.product.name} ({ln.variant.sku})")
        c.drawRightString(540, y, f"{ln.qty * ln.unit_price:.2f} EUR")
    a = amounts(order)
    for label, key in (("Net", "net"), ("VAT 19%", "vat"), ("Total", "gross")):
        y -= 18
        c.drawString(380, y, label)
        c.drawRightString(540, y, f"{a[key]:.2f} EUR")
    c.showPage()
    c.save()
    return path


def run(session, out_dir=None):
    from shop.db import Order
    out = Path(out_dir or report_dir() / "invoices")
    out.mkdir(parents=True, exist_ok=True)
    log, files = JobLogger("invoices"), []
    for o in session.scalars(select(Order).where(Order.status == "confirmed").order_by(Order.id)):
        p = render_invoice(o, out)
        files.append(p)
        log.info("invoice_created", order_id=o.id, file=p.name, **amounts(o))
    log.info("invoices_complete", count=len(files))
    return files


def main(argv=None):
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    from shop.db import Session, init_db
    init_db()
    with Session() as s:
        files = run(s)
    print(f"{len(files)} invoices written")
    return files


if __name__ == "__main__":
    main()
