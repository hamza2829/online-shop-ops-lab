import os
import socket
import threading
import time

import pytest
import requests
import uvicorn

MOCK_PORTS = {"payment": 19001, "shipping": 19002, "warehouse": 19003}
SHOP_PORT = 18000


def free(port):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def serve(app, port):
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(100):
        try:
            if requests.get(f"http://127.0.0.1:{port}/api/health" if port == SHOP_PORT else f"http://127.0.0.1:{port}/health", timeout=0.5).ok:
                return server
        except requests.RequestException:
            time.sleep(0.1)
    raise RuntimeError(f"server on {port} did not start")


BASE = __import__("pathlib").Path(__import__("tempfile").mkdtemp())
os.environ.setdefault("DATABASE_URL", f"sqlite:///{BASE / 'test.db'}")
os.environ.update(LOG_DIR=str(BASE / "logs"), REPORT_DIR=str(BASE / "reports"),
                  CONNECTOR_RETRIES="2", CONNECTOR_TIMEOUT="0.5",
                  **{f"{k.upper()}_URL": f"http://127.0.0.1:{p}" for k, p in MOCK_PORTS.items()})


@pytest.fixture(scope="session", autouse=True)
def env():
    return BASE


def _unused(base):
    os.environ.update(LOG_DIR=str(base / "logs"), REPORT_DIR=str(base / "reports"), CONNECTOR_RETRIES="2",
                      CONNECTOR_TIMEOUT="0.5", **{f"{k.upper()}_URL": f"http://127.0.0.1:{p}" for k, p in MOCK_PORTS.items()})


@pytest.fixture(scope="session")
def mocks(env):
    from integrations import mocks as m
    apps = {"payment": m.payment_app, "shipping": m.shipping_app, "warehouse": m.warehouse_app}
    return {k: serve(apps[k], p) for k, p in MOCK_PORTS.items() if free(p)}


@pytest.fixture
def db(env):
    from shop.db import Session, init_db
    init_db(reset=True)
    with Session() as s:
        yield s


@pytest.fixture
def conn(mocks):
    from integrations.connectors import default_connectors
    return default_connectors()


@pytest.fixture
def client(db, mocks):
    from fastapi.testclient import TestClient
    from shop.main import app
    with TestClient(app) as c:
        yield c


CUSTOMER = {"name": "Erika Muster", "email": "erika@example.com", "street": "Hauptstr. 1", "zip": "10115",
            "city": "Berlin", "country": "DE"}


@pytest.fixture
def customer():
    return dict(CUSTOMER)


@pytest.fixture
def make_order(db, conn, customer):
    from shop import services
    from shop.db import Variant

    def _make(sku="EB-01-M", qty=1, simulate=None, **cust):
        v = db.query(Variant).filter_by(sku=sku).one()
        return services.checkout(db, {v.id: qty}, {**customer, **cust}, conn, simulate)
    return _make


@pytest.fixture(scope="session")
def shop_url(mocks):
    from shop.db import init_db
    from shop.main import app
    init_db(reset=True)
    serve(app, SHOP_PORT)
    return f"http://127.0.0.1:{SHOP_PORT}"
