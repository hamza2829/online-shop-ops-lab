import pytest

from shop.catalog import catalog


def test_catalog_has_30_products():
    assert len(catalog()) == 30


def test_catalog_has_bikes_and_parts():
    cats = [p["category"] for p in catalog()]
    assert cats.count("e-bike") == 12 and len(set(cats)) > 3


def test_every_product_has_variants_and_unique_skus():
    skus = [v["sku"] for p in catalog() for v in p["variants"]]
    assert all(p["variants"] for p in catalog()) and len(skus) == len(set(skus))


def test_products_endpoint(client):
    assert len(client.get("/api/products").json()) == 30


def test_products_filter_by_category(client):
    data = client.get("/api/products", params={"category": "e-bike"}).json()
    assert len(data) == 12 and all(p["category"] == "e-bike" for p in data)


def test_product_page(client):
    p = client.get("/api/products/1").json()
    assert p["name"].startswith("E-Bike") and len(p["variants"]) == 3


def test_unknown_product_404(client):
    assert client.get("/api/products/999").status_code == 404


def test_pricelist(client):
    rows = client.get("/api/pricelist").json()
    assert len(rows) == sum(len(p["variants"]) for p in catalog()) and all(r["price"] > 0 for r in rows)


def test_frontend_served(client):
    r = client.get("/")
    assert "synthetic" in r.text and client.get("/static/app.js").status_code == 200


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}
