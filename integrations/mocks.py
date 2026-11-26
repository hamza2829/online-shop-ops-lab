"""Mock payment, shipping and warehouse servers with failure injection (X-Mock-Fail header or MOCK_FAIL_RATE).

Run: uvicorn integrations.mocks:payment_app --port 9001 (shipping_app 9002, warehouse_app 9003).
Modes: error (503), timeout (slow response), flaky (first call per X-Mock-Key fails), decline (payment 402).
"""
import csv
import io
import os
import random
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel

EXPORT = Path(os.getenv("WAREHOUSE_EXPORT", Path(__file__).resolve().parent.parent / "data" / "warehouse_export.csv"))
RNG = random.Random(int(os.getenv("MOCK_SEED", "1")))
FAIL_RATE = float(os.getenv("MOCK_FAIL_RATE", "0"))
TIMEOUT_S = float(os.getenv("MOCK_TIMEOUT_S", "1.5"))
FLAKY = {}


def err(code, error):
    return JSONResponse({"error": error}, status_code=code)


def fault(request):
    mode, key = request.headers.get("x-mock-fail"), request.headers.get("x-mock-key", "")
    if mode == "flaky":
        FLAKY[key] = FLAKY.get(key, 0) + 1
        return err(503, "unavailable") if FLAKY[key] == 1 else None
    if mode is None and FAIL_RATE and RNG.random() < FAIL_RATE:
        mode = "error"
    if mode == "timeout":
        time.sleep(TIMEOUT_S)
    return err(503, "unavailable") if mode == "error" else None


class AuthIn(BaseModel):
    order_id: int
    amount: float
    currency: str = "EUR"


class Address(BaseModel):
    street: str = ""
    zip: str = ""
    city: str = ""
    country: str = ""


class LabelIn(BaseModel):
    order_id: int
    address: Address


def make_payment_app():
    app, auths = FastAPI(title="Mock Payment"), {}
    app.get("/health")(lambda: {"status": "ok"})

    @app.post("/v1/authorizations")
    def authorize(body: AuthIn, request: Request):
        if (r := fault(request)) is not None:
            return r
        if request.headers.get("x-mock-fail") == "decline":
            return err(402, "card_declined")
        if body.amount <= 0:
            return err(422, "invalid_amount")
        aid = "AUTH-" + uuid.uuid4().hex[:10].upper()
        auths[aid] = {"id": aid, "order_id": body.order_id, "amount": body.amount, "status": "authorized"}
        return JSONResponse(auths[aid], status_code=201)

    @app.post("/v1/authorizations/{aid}/capture")
    def capture(aid: str, request: Request):
        if (r := fault(request)) is not None:
            return r
        if aid not in auths:
            return err(404, "not_found")
        if auths[aid]["status"] == "captured":
            return err(409, "already_captured")
        auths[aid]["status"] = "captured"
        return auths[aid]

    @app.get("/v1/authorizations/{aid}")
    def get_auth(aid: str):
        return auths[aid] if aid in auths else err(404, "not_found")

    return app


def make_shipping_app():
    app, labels = FastAPI(title="Mock Shipping"), {}
    app.get("/health")(lambda: {"status": "ok"})

    @app.post("/v1/labels")
    def label(body: LabelIn, request: Request):
        if (r := fault(request)) is not None:
            return r
        a = body.address
        if not all([a.street.strip(), a.zip.strip(), a.city.strip(), a.country.strip()]):
            return err(422, "invalid_address")
        trk = "TRK" + uuid.uuid4().hex[:9].upper()
        labels[trk] = {"tracking": trk, "order_id": body.order_id, "status": "label_created"}
        return JSONResponse(labels[trk], status_code=201)

    @app.get("/v1/tracking/{trk}")
    def tracking(trk: str):
        return labels[trk] if trk in labels else err(404, "not_found")

    return app


def read_export():
    return EXPORT.read_text()


def make_warehouse_app():
    app = FastAPI(title="Mock Warehouse")
    app.get("/health")(lambda: {"status": "ok"})

    @app.get("/v1/stock")
    def stock(request: Request):
        if (r := fault(request)) is not None:
            return r
        rows = []
        for row in csv.DictReader(io.StringIO(read_export())):
            try:
                rows.append({"sku": row["sku"], "stock": int(row["stock"])})
            except ValueError:
                continue
        return rows

    @app.get("/v1/export.csv", response_class=PlainTextResponse)
    def export(request: Request):
        if (r := fault(request)) is not None:
            return r
        return read_export()

    return app


payment_app, shipping_app, warehouse_app = make_payment_app(), make_shipping_app(), make_warehouse_app()
