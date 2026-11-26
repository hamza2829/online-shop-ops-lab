"""Order validation: address, stock and fraud-style rules. Pure function plus a job over pending orders."""
import argparse
import json
import re

from sqlalchemy import select

from automation.joblog import JobLogger, report_dir

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", re.I)
ZIP = {"DE": r"\d{5}", "AT": r"\d{4}", "CH": r"\d{4}", "NL": r"\d{4}\s?[A-Z]{2}", "FR": r"\d{5}"}
DISPOSABLE = {"mailinator.com", "trashmail.com", "tempmail.dev"}
HIGH_VALUE = 8000.0
MAX_QTY = 5


def validate_order(o):
    """Return a list of issue codes; empty list means the order is valid."""
    c, issues = o["customer"], []
    for f in ("name", "street", "zip", "city"):
        if not str(c.get(f, "")).strip():
            issues.append(f"missing_{f}")
    country = str(c.get("country", "")).upper()
    if country not in ZIP:
        issues.append("unsupported_country")
    elif c.get("zip") and not re.fullmatch(ZIP[country], str(c["zip"]).strip(), re.I):
        issues.append("invalid_zip")
    email = str(c.get("email", ""))
    if not EMAIL.match(email):
        issues.append("invalid_email")
    elif email.split("@")[1].lower() in DISPOSABLE:
        issues.append("fraud_disposable_email")
    for ln in o["lines"]:
        if ln["qty"] > ln["stock"]:
            issues.append(f"insufficient_stock:{ln['sku']}")
        if ln["qty"] > MAX_QTY:
            issues.append(f"fraud_bulk_quantity:{ln['sku']}")
    if o["total"] > HIGH_VALUE and o.get("previous_orders", 0) == 0:
        issues.append("fraud_high_value_new_customer")
    return issues


def run(session):
    from shop.db import Order
    from shop.services import validation_input
    log, result = JobLogger("validation"), {"checked": 0, "valid": 0, "rejected": 0}
    for o in session.scalars(select(Order).where(Order.status == "pending")):
        issues = validate_order(validation_input(session, o))
        result["checked"] += 1
        if issues:
            o.status, o.last_error = "rejected", "validation: " + ",".join(issues)
            result["rejected"] += 1
            log.warning("order_rejected", order_id=o.id, issues=issues)
        else:
            o.status = "validated"
            result["valid"] += 1
            log.info("order_valid", order_id=o.id)
    session.commit()
    log.info("validation_complete", **result)
    return result


def main(argv=None):
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    from shop.db import Session, init_db
    init_db()
    with Session() as s:
        r = run(s)
    (report_dir() / "validation_summary.json").write_text(json.dumps(r, indent=2))
    print(json.dumps(r))
    return r


if __name__ == "__main__":
    main()
