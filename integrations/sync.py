"""Scheduled stock and price sync from the warehouse export. Every change is logged."""
import argparse
import csv
import io
import json
from pathlib import Path

from sqlalchemy import select

from automation.joblog import JobLogger, report_dir
from integrations.connectors import default_connectors
from shop.db import Session, Variant, init_db

DEFAULT = Path(__file__).resolve().parent.parent / "data" / "warehouse_export.csv"


def parse_export(text, log):
    rows, bad = [], 0
    for line, r in enumerate(csv.DictReader(io.StringIO(text)), start=2):
        try:
            row = {"sku": r["sku"].strip().upper(), "stock": int(r["stock"]), "price": round(float(r["price"]), 2)}
            if row["stock"] < 0 or row["price"] <= 0:
                raise ValueError("negative stock or non-positive price")
            rows.append(row)
        except (KeyError, ValueError, TypeError, AttributeError) as e:
            bad += 1
            log.warning("bad_row", line=line, error=str(e))
    return rows, bad


def run_sync(session, text, log=None):
    log = log or JobLogger("sync")
    rows, bad = parse_export(text, log)
    variants = {v.sku: v for v in session.scalars(select(Variant))}
    s = {"rows": len(rows) + bad, "valid_rows": len(rows), "bad_rows": bad, "stock_changes": 0,
         "price_changes": 0, "unknown_skus": 0, "unchanged": 0}
    for r in rows:
        v = variants.get(r["sku"])
        if v is None:
            s["unknown_skus"] += 1
            log.warning("unknown_sku", sku=r["sku"])
            continue
        changed = False
        if v.stock != r["stock"]:
            log.info("stock_changed", sku=v.sku, old=v.stock, new=r["stock"])
            v.stock, changed = r["stock"], True
            s["stock_changes"] += 1
        if abs(v.price - r["price"]) > 0.001:
            log.info("price_changed", sku=v.sku, old=v.price, new=r["price"])
            v.price, changed = r["price"], True
            s["price_changes"] += 1
        s["unchanged"] += not changed
    session.commit()
    log.info("sync_complete", **s)
    return s


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--file", default=str(DEFAULT))
    p.add_argument("--from-api", action="store_true", help="fetch the export from the warehouse mock")
    a = p.parse_args(argv)
    init_db()
    text = default_connectors().warehouse.export_csv() if a.from_api else Path(a.file).read_text()
    with Session() as s:
        summary = run_sync(s, text)
    (report_dir() / "sync_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary))
    return summary


if __name__ == "__main__":
    main()
