import pytest

from automation import invoices, reports, retry_queue, validation
from automation.joblog import read_logs

GOOD = {"customer": {"name": "A", "email": "a@example.com", "street": "S 1", "zip": "10115", "city": "Berlin",
                     "country": "DE"}, "total": 100.0, "previous_orders": 0, "lines": [{"sku": "X", "qty": 1, "stock": 5}]}


def with_(**kw):
    o = {**GOOD, "customer": {**GOOD["customer"]}}
    for k, v in kw.items():
        (o["customer"] if k in o["customer"] else o)[k] = v
    return o


def test_valid_order_has_no_issues():
    assert validation.validate_order(GOOD) == []


@pytest.mark.parametrize("field,value,issue", [
    ("zip", "1234", "invalid_zip"), ("country", "US", "unsupported_country"), ("email", "nope", "invalid_email"),
    ("email", "x@mailinator.com", "fraud_disposable_email"), ("street", " ", "missing_street")])
def test_validation_rules(field, value, issue):
    assert issue in validation.validate_order(with_(**{field: value}))


def test_stock_and_bulk_rules():
    o = with_(lines=[{"sku": "X", "qty": 6, "stock": 2}])
    assert {"insufficient_stock:X", "fraud_bulk_quantity:X"} <= set(validation.validate_order(o))


def test_high_value_new_customer_flag():
    assert "fraud_high_value_new_customer" in validation.validate_order(with_(total=9000.0))
    assert validation.validate_order(with_(total=9000.0, previous_orders=2)) == []


def test_validation_job_on_pending(db, customer):
    from shop import services
    from shop.db import Variant
    v = db.query(Variant).filter_by(sku="EB-01-M").one()
    services.create_order(db, {v.id: 1}, customer)
    services.create_order(db, {v.id: 1}, {**customer, "zip": "x"})
    db.commit()
    assert validation.run(db) == {"checked": 2, "valid": 1, "rejected": 1}


def test_invoice_pdf_created(db, make_order, tmp_path):
    make_order()
    files = invoices.run(db, tmp_path)
    assert len(files) == 1 and files[0].read_bytes().startswith(b"%PDF")


def test_invoice_amounts(db, make_order):
    o = make_order(qty=1)
    a = invoices.amounts(o)
    assert a["gross"] == o.total and round(a["net"] + a["vat"], 2) == a["gross"]


def test_daily_report_csv_and_html(db, make_order, tmp_path):
    o = make_order()
    r = reports.daily_report(db, tmp_path, "2026-01-01")
    assert r["revenue"] == o.total and r["csv"].exists() and "synthetic" in r["html"].read_text()


def test_low_stock_alert(db, tmp_path):
    low = reports.low_stock_alert(db, 3, tmp_path)
    assert low and all(i["stock"] <= 3 for i in low) and (tmp_path / "low_stock_alert.json").exists()


def test_retry_queue_recovers_failed_order(db, conn, make_order):
    o = make_order(simulate={"shipping": "error"})
    assert o.status == "shipping_failed" and o.payment_status == "captured"
    r = retry_queue.run(db, conn)
    assert r["recovered"] == 1 and o.status == "confirmed" and o.attempts == 1


def test_retry_does_not_reduce_stock_twice(db, conn, make_order):
    from shop.db import Variant
    v = db.query(Variant).filter_by(sku="EB-01-M").one()
    before = v.stock
    make_order(simulate={"shipping": "error"})
    retry_queue.run(db, conn)
    assert v.stock == before - 1


def test_retry_dead_letter_after_max_attempts(db, conn, make_order):
    o = make_order(simulate={"payment": "error"})
    o.attempts = 3
    db.commit()
    assert retry_queue.run(db, conn)["dead_letter"] == 1 and o.status == "dead_letter"


def test_jobs_write_structured_logs(db, tmp_path):
    reports.low_stock_alert(db, 3, tmp_path)
    assert any(r["job"] == "low_stock" and "ts" in r for r in read_logs())
