"""Daily sales and stock report (CSV + HTML) and the low stock alert."""
import argparse
import csv
import html
import json
from collections import defaultdict
from datetime import date

from sqlalchemy import select

from automation.joblog import JobLogger, report_dir

LOW_STOCK = 3


def sales(session):
    from shop.db import Order
    by_status, revenue, units = defaultdict(int), 0.0, defaultdict(int)
    for o in session.scalars(select(Order)):
        by_status[o.status] += 1
        if o.status == "confirmed":
            revenue += o.total
            for ln in o.lines:
                units[ln.variant.sku] += ln.qty
    return {"orders": sum(by_status.values()), "by_status": dict(by_status), "revenue": round(revenue, 2),
            "units": dict(units)}


def stock_rows(session):
    from shop.db import Variant
    return [{"sku": v.sku, "product": v.product.name, "label": v.label, "price": v.price, "stock": v.stock}
            for v in session.scalars(select(Variant).order_by(Variant.id))]


def daily_report(session, out=None, day=None):
    out, day = out or report_dir(), day or date.today().isoformat()
    s, rows = sales(session), stock_rows(session)
    for r in rows:
        r["sold_today"] = s["units"].get(r["sku"], 0)
    csv_path = out / f"daily_report_{day}.csv"
    with csv_path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    table = "".join(f"<tr><td>{html.escape(r['sku'])}</td><td>{html.escape(r['product'])}</td><td>{r['price']:.2f}</td>"
                    f"<td>{r['stock']}</td><td>{r['sold_today']}</td></tr>" for r in rows)
    status = ", ".join(f"{k}: {v}" for k, v in sorted(s["by_status"].items())) or "none"
    html_path = out / f"daily_report_{day}.html"
    html_path.write_text(f"<html><head><meta charset='utf-8'><title>Daily report {day}</title></head><body>"
                         f"<h1>Daily sales and stock report {day} (synthetic data)</h1>"
                         f"<p>Orders: {s['orders']} ({status}) | Revenue: {s['revenue']:.2f} EUR</p>"
                         f"<table border='1'><tr><th>SKU</th><th>Product</th><th>Price</th><th>Stock</th><th>Sold</th></tr>"
                         f"{table}</table></body></html>")
    JobLogger("daily_report").info("report_written", csv=csv_path.name, html=html_path.name,
                                   orders=s["orders"], revenue=s["revenue"])
    return {"csv": csv_path, "html": html_path, **s}


def low_stock_alert(session, threshold=LOW_STOCK, out=None):
    out = out or report_dir()
    log = JobLogger("low_stock")
    low = [r for r in stock_rows(session) if r["stock"] <= threshold]
    for r in low:
        log.warning("low_stock", sku=r["sku"], stock=r["stock"], threshold=threshold)
    (out / "low_stock_alert.json").write_text(json.dumps({"threshold": threshold, "items": low}, indent=2))
    log.info("low_stock_complete", count=len(low))
    return low


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("job", choices=["daily", "low-stock"])
    p.add_argument("--threshold", type=int, default=LOW_STOCK)
    a = p.parse_args(argv)
    from shop.db import Session, init_db
    init_db()
    with Session() as s:
        r = daily_report(s) if a.job == "daily" else low_stock_alert(s, a.threshold)
    print(f"{a.job}: {len(r) if isinstance(r, list) else r['orders']} items")
    return r


if __name__ == "__main__":
    main()
