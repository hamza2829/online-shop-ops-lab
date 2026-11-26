import pytest


def cart(client, variant_id=2, qty=1):
    cid = client.post("/api/carts").json()["cart_id"]
    r = client.post(f"/api/carts/{cid}/items", json={"variant_id": variant_id, "qty": qty})
    return cid, r


def test_add_to_cart_total(client):
    cid, r = cart(client, 2, 2)
    body = r.json()
    assert r.status_code == 201 and body["total"] == body["lines"][0]["line_total"]


def test_add_same_item_accumulates(client):
    cid, _ = cart(client, 2, 1)
    r = client.post(f"/api/carts/{cid}/items", json={"variant_id": 2, "qty": 1})
    assert r.json()["lines"][0]["qty"] == 2


def test_insufficient_stock_409(client):
    _, r = cart(client, 2, 999)
    assert r.status_code == 409


@pytest.mark.parametrize("qty", [0, -1])
def test_invalid_qty_422(client, qty):
    _, r = cart(client, 2, qty)
    assert r.status_code == 422


def test_unknown_variant_404(client):
    _, r = cart(client, 9999, 1)
    assert r.status_code == 404


def test_unknown_cart_404(client):
    assert client.get("/api/carts/nope").status_code == 404


def test_remove_item(client):
    cid, _ = cart(client)
    assert client.delete(f"/api/carts/{cid}/items/2").json()["lines"] == []


def test_checkout_empty_cart_400(client, customer):
    cid = client.post("/api/carts").json()["cart_id"]
    assert client.post("/api/checkout", json={"cart_id": cid, "customer": customer}).status_code == 400


def test_checkout_confirms_with_tracking(client, customer):
    cid, _ = cart(client)
    o = client.post("/api/checkout", json={"cart_id": cid, "customer": customer}).json()
    assert o["status"] == "confirmed" and o["tracking"].startswith("TRK") and o["payment_status"] == "captured"
    assert client.get(f"/api/orders/{o['id']}").json()["status"] == "confirmed"


def test_checkout_reduces_stock(client, customer):
    before = client.get("/api/products/1").json()["variants"][1]["stock"]
    cid, _ = cart(client, 2, 1)
    client.post("/api/checkout", json={"cart_id": cid, "customer": customer})
    assert client.get("/api/products/1").json()["variants"][1]["stock"] == before - 1


def test_checkout_payment_failure_sets_status(client, customer):
    cid, _ = cart(client)
    o = client.post("/api/checkout", json={"cart_id": cid, "customer": customer, "simulate": {"payment": "error"}}).json()
    assert o["status"] == "payment_failed" and o["payment_status"] is None


def test_checkout_rejected_by_validation(client, customer):
    cid, _ = cart(client)
    o = client.post("/api/checkout", json={"cart_id": cid, "customer": {**customer, "zip": "ABC"}}).json()
    assert o["status"] == "rejected" and "invalid_zip" in o["last_error"]


def test_unknown_order_404(client):
    assert client.get("/api/orders/424242").status_code == 404
