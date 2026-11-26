"""Shop-side connectors to payment, shipping and warehouse with timeouts and retries."""
import os
import time
import uuid
from dataclasses import dataclass

import requests


class IntegrationError(Exception):
    def __init__(self, service, cause, detail=""):
        super().__init__(f"{service}:{cause} {detail}".strip())
        self.service, self.cause, self.detail = service, cause, detail


class Client:
    """HTTP client: retries timeouts, connection errors and 5xx with exponential backoff; 4xx fail fast."""

    def __init__(self, service, base, timeout=2.0, retries=2, backoff=0.05):
        self.service, self.base = service, base.rstrip("/")
        self.timeout, self.retries, self.backoff = timeout, retries, backoff
        self.session = requests.Session()
        self.calls = 0

    def call(self, method, path, fail=None, **kw):
        headers = {"X-Mock-Key": uuid.uuid4().hex}
        if fail:
            headers["X-Mock-Fail"] = fail
        last = ("unknown", "")
        for attempt in range(self.retries + 1):
            self.calls += 1
            try:
                r = self.session.request(method, self.base + path, timeout=self.timeout, headers=headers, **kw)
            except requests.Timeout:
                last = ("timeout", f"after {self.timeout}s")
            except requests.ConnectionError:
                last = ("unavailable", "connection failed")
            else:
                if r.status_code < 400:
                    return r.json() if "json" in r.headers.get("content-type", "") else r.text
                if r.status_code < 500:
                    body = r.json() if "json" in r.headers.get("content-type", "") else {}
                    raise IntegrationError(self.service, str(body.get("error") or "rejected"), f"HTTP {r.status_code}")
                last = ("server_error", f"HTTP {r.status_code}")
            if attempt < self.retries:
                time.sleep(self.backoff * 2 ** attempt)
        raise IntegrationError(self.service, *last)


class PaymentConnector:
    def __init__(self, base, **kw):
        self.client = Client("payment", base, **kw)

    def authorize(self, order_id, amount, currency="EUR", fail=None):
        return self.client.call("POST", "/v1/authorizations", fail=fail,
                                json={"order_id": order_id, "amount": amount, "currency": currency})

    def capture(self, auth_id, fail=None):
        return self.client.call("POST", f"/v1/authorizations/{auth_id}/capture", fail=fail)


class ShippingConnector:
    def __init__(self, base, **kw):
        self.client = Client("shipping", base, **kw)

    def create_label(self, order_id, address, fail=None):
        return self.client.call("POST", "/v1/labels", fail=fail, json={"order_id": order_id, "address": address})

    def track(self, tracking):
        return self.client.call("GET", f"/v1/tracking/{tracking}")


class WarehouseConnector:
    def __init__(self, base, **kw):
        self.client = Client("warehouse", base, **kw)

    def stock(self, fail=None):
        return self.client.call("GET", "/v1/stock", fail=fail)

    def export_csv(self, fail=None):
        return self.client.call("GET", "/v1/export.csv", fail=fail)


@dataclass
class Connectors:
    payment: PaymentConnector
    shipping: ShippingConnector
    warehouse: WarehouseConnector


def default_connectors():
    kw = {"timeout": float(os.getenv("CONNECTOR_TIMEOUT", "2.0")), "retries": int(os.getenv("CONNECTOR_RETRIES", "2"))}
    return Connectors(PaymentConnector(os.getenv("PAYMENT_URL", "http://127.0.0.1:9001"), **kw),
                      ShippingConnector(os.getenv("SHIPPING_URL", "http://127.0.0.1:9002"), **kw),
                      WarehouseConnector(os.getenv("WAREHOUSE_URL", "http://127.0.0.1:9003"), **kw))
