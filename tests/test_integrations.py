import pytest
import requests

from integrations.connectors import Client, IntegrationError


def test_payment_authorize_and_capture(conn):
    a = conn.payment.authorize(1, 99.5)
    assert a["status"] == "authorized" and conn.payment.capture(a["id"])["status"] == "captured"


def test_double_capture_conflict(conn):
    a = conn.payment.authorize(1, 10)
    conn.payment.capture(a["id"])
    with pytest.raises(IntegrationError) as e:
        conn.payment.capture(a["id"])
    assert e.value.cause == "already_captured"


def test_card_declined_fails_fast(conn):
    with pytest.raises(IntegrationError) as e:
        conn.payment.authorize(1, 10, fail="decline")
    assert e.value.cause == "card_declined" and conn.payment.client.calls == 1


def test_invalid_amount_rejected(conn):
    with pytest.raises(IntegrationError) as e:
        conn.payment.authorize(1, 0)
    assert e.value.cause == "invalid_amount"


def test_retry_recovers_flaky(conn):
    a = conn.payment.authorize(1, 10, fail="flaky")
    assert a["status"] == "authorized" and conn.payment.client.calls == 2


def test_server_error_exhausts_retries(conn):
    with pytest.raises(IntegrationError) as e:
        conn.shipping.create_label(1, {"street": "a", "zip": "1", "city": "b", "country": "DE"}, fail="error")
    assert e.value.cause == "server_error" and conn.shipping.client.calls == 3


def test_timeout_is_reported(mocks):
    c = Client("payment", "http://127.0.0.1:19001", timeout=0.2, retries=1, backoff=0)
    with pytest.raises(IntegrationError) as e:
        c.call("POST", "/v1/authorizations", fail="timeout", json={"order_id": 1, "amount": 5})
    assert e.value.cause == "timeout" and c.calls == 2


def test_connection_refused_is_unavailable():
    c = Client("warehouse", "http://127.0.0.1:1", timeout=0.2, retries=0)
    with pytest.raises(IntegrationError) as e:
        c.call("GET", "/v1/stock")
    assert e.value.cause == "unavailable"


def test_shipping_label_and_tracking(conn):
    lab = conn.shipping.create_label(5, {"street": "a 1", "zip": "10115", "city": "Berlin", "country": "DE"})
    assert conn.shipping.track(lab["tracking"])["order_id"] == 5


def test_shipping_rejects_bad_address(conn):
    with pytest.raises(IntegrationError) as e:
        conn.shipping.create_label(5, {"street": "", "zip": "", "city": "", "country": ""})
    assert e.value.cause == "invalid_address"


def test_unknown_tracking(conn):
    with pytest.raises(IntegrationError):
        conn.shipping.track("TRKNOPE")


def test_warehouse_stock_skips_bad_rows(conn):
    rows = conn.warehouse.stock()
    assert rows and all(isinstance(r["stock"], int) for r in rows)


def test_warehouse_export_csv(conn):
    assert conn.warehouse.export_csv().startswith("sku,stock,price")


def test_mock_health_endpoints(mocks):
    for p in (19001, 19002, 19003):
        assert requests.get(f"http://127.0.0.1:{p}/health").json() == {"status": "ok"}


def test_capture_unknown_auth(conn):
    with pytest.raises(IntegrationError) as e:
        conn.payment.capture("AUTH-NOPE")
    assert e.value.cause == "not_found"


def test_get_authorization(mocks, conn):
    a = conn.payment.authorize(2, 20)
    assert requests.get(f"http://127.0.0.1:19001/v1/authorizations/{a['id']}").json()["amount"] == 20
    assert requests.get("http://127.0.0.1:19001/v1/authorizations/X").status_code == 404
