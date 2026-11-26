"""Playwright smoke test: product page -> cart -> checkout -> order status."""
import pytest

pytest.importorskip("playwright")


@pytest.mark.e2e
def test_checkout_flow(page, shop_url):
    page.goto(shop_url + "/#/product/1")
    page.select_option("#variant", index=1)
    page.click("#add-to-cart")
    page.wait_for_selector("#msg:has-text('Added')")
    page.click("#go-cart")
    page.wait_for_selector("#cart-lines li")
    page.click("#to-checkout")
    for f, v in {"name": "Erika Muster", "email": "erika@example.com", "street": "Hauptstr. 1", "zip": "10115",
                 "city": "Berlin", "country": "DE"}.items():
        page.fill(f"#{f}", v)
    page.click("#place-order")
    page.wait_for_selector("#order-status")
    assert "confirmed" in page.inner_text("#order-status")
    assert "TRK" in page.inner_text("#tracking")
