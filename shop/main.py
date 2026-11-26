"""Synthetic e-bike shop API + static frontend."""
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import select

from integrations.connectors import default_connectors
from shop import services
from shop.db import Order, Product, Session, Variant, init_db

STATIC = Path(__file__).parent / "static"
CARTS = {}


@asynccontextmanager
async def lifespan(app):
    init_db()
    yield


app = FastAPI(title="E-Bike Shop (synthetic)", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class ItemIn(BaseModel):
    variant_id: int
    qty: int = Field(1, ge=1)


class CustomerIn(BaseModel):
    name: str
    email: str
    street: str
    zip: str
    city: str
    country: str = Field(min_length=2, max_length=2)


class CheckoutIn(BaseModel):
    cart_id: str
    customer: CustomerIn
    simulate: Optional[dict] = None  # mock-only failure injection for demos and tests


def db():
    with Session() as s:
        yield s


def get_conn():
    return default_connectors()


def product_out(p):
    return {"id": p.id, "name": p.name, "category": p.category, "description": p.description,
            "variants": [{"id": v.id, "sku": v.sku, "label": v.label, "price": v.price, "stock": v.stock}
                         for v in p.variants]}


def cart_out(s, cid):
    lines, total = [], 0.0
    for vid, qty in CARTS[cid].items():
        v = s.get(Variant, vid)
        lines.append({"variant_id": vid, "sku": v.sku, "name": v.product.name, "label": v.label,
                      "qty": qty, "line_total": round(v.price * qty, 2)})
        total += v.price * qty
    return {"cart_id": cid, "lines": lines, "total": round(total, 2)}


def cart_or_404(cid):
    if cid not in CARTS:
        raise HTTPException(404, "cart not found")
    return CARTS[cid]


@app.get("/", response_class=HTMLResponse)
def index():
    return (STATIC / "index.html").read_text()


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/products")
def products(category: Optional[str] = None, s=Depends(db)):
    q = select(Product).order_by(Product.id)
    if category:
        q = q.where(Product.category == category)
    return [product_out(p) for p in s.scalars(q)]


@app.get("/api/products/{pid}")
def product(pid: int, s=Depends(db)):
    p = s.get(Product, pid)
    if not p:
        raise HTTPException(404, "product not found")
    return product_out(p)


@app.get("/api/pricelist")
def pricelist(s=Depends(db)):
    return [{"sku": v.sku, "product": v.product.name, "label": v.label, "price": v.price}
            for v in s.scalars(select(Variant).order_by(Variant.id))]


@app.post("/api/carts", status_code=201)
def new_cart():
    cid = uuid.uuid4().hex
    CARTS[cid] = {}
    return {"cart_id": cid}


@app.get("/api/carts/{cid}")
def get_cart(cid: str, s=Depends(db)):
    cart_or_404(cid)
    return cart_out(s, cid)


@app.post("/api/carts/{cid}/items", status_code=201)
def add_item(cid: str, item: ItemIn, s=Depends(db)):
    cart = cart_or_404(cid)
    v = s.get(Variant, item.variant_id)
    if not v:
        raise HTTPException(404, "variant not found")
    qty = cart.get(v.id, 0) + item.qty
    if qty > v.stock:
        raise HTTPException(409, "insufficient stock")
    cart[v.id] = qty
    return cart_out(s, cid)


@app.delete("/api/carts/{cid}/items/{vid}")
def remove_item(cid: str, vid: int, s=Depends(db)):
    cart_or_404(cid).pop(vid, None)
    return cart_out(s, cid)


@app.post("/api/checkout", status_code=201)
def checkout(body: CheckoutIn, s=Depends(db), conn=Depends(get_conn)):
    cart = cart_or_404(body.cart_id)
    if not cart:
        raise HTTPException(400, "cart is empty")
    order = services.checkout(s, dict(cart), body.customer.model_dump(), conn, body.simulate)
    CARTS.pop(body.cart_id, None)
    return services.order_out(order)


@app.get("/api/orders/{oid}")
def get_order(oid: int, s=Depends(db)):
    o = s.get(Order, oid)
    if not o:
        raise HTTPException(404, "order not found")
    return services.order_out(o)
