from integrations import sync
from automation.joblog import JobLogger, read_logs
from shop.db import Variant

EXPORT = "sku,stock,price\nEB-01-S,99,1999.00\neb-01-m , 4 ,2100.00\nEB-99-X,1,10\nPT-13-STANDARD,lots,5\nPT-14-STANDARD,-1,5\n"


def test_sync_updates_stock_and_price(db):
    s = sync.run_sync(db, EXPORT)
    v = db.query(Variant).filter_by(sku="EB-01-S").one()
    assert v.stock == 99 and v.price == 1999.0 and s["stock_changes"] >= 1


def test_sync_normalizes_sku_case_and_spaces(db):
    sync.run_sync(db, EXPORT)
    assert db.query(Variant).filter_by(sku="EB-01-M").one().stock == 4


def test_sync_counts_bad_and_unknown(db):
    s = sync.run_sync(db, EXPORT)
    assert s["bad_rows"] == 2 and s["unknown_skus"] == 1 and s["rows"] == 5


def test_sync_is_idempotent(db):
    sync.run_sync(db, EXPORT)
    s = sync.run_sync(db, EXPORT)
    assert s["stock_changes"] == 0 and s["price_changes"] == 0


def test_sync_logs_every_change(db):
    s = sync.run_sync(db, EXPORT, JobLogger("sync_test"))
    events = [r for r in read_logs() if r["job"] == "sync_test" and r["event"].endswith("_changed")]
    assert len(events) >= s["stock_changes"] + s["price_changes"]


def test_sync_full_export_file(db):
    s = sync.run_sync(db, sync.DEFAULT.read_text())
    assert s["valid_rows"] > 50 and s["bad_rows"] == 2 and s["unknown_skus"] == 1


def test_sync_main_from_api(db, mocks):
    assert sync.main(["--from-api"])["rows"] > 50
