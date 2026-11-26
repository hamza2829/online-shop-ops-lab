"""Checkout and fulfilment logic shared by the API and the retry job."""
from sqlalchemy import func, select

from automation.joblog import JobLogger
from automation.validation import validate_order
from integrations.connectors import IntegrationError
from shop.db import Customer, Order, OrderLine, Variant


def address(c):
    return {"street": c.street, "zip": c.zip, "city": c.city, "country": c.country}


def validation_input(session, order):
    c = order.customer
    prev = session.scalar(select(func.count()).select_from(Order).join(Customer)
                          .where(Customer.email == c.email, Order.id != order.id)) or 0
    return {"customer": {"name": c.name, "email": c.email, **address(c)}, "total": order.total,
            "previous_orders": prev,
            "lines": [{"sku": ln.variant.sku, "qty": ln.qty, "stock": ln.variant.stock} for ln in order.lines]}


def create_order(session, cart, customer):
    cust = Customer(**customer)
    session.add(cust)
    order = Order(customer=cust, status="pending")
    total = 0.0
    for vid, qty in cart.items():
        v = session.get(Variant, vid)
        order.lines.append(OrderLine(variant=v, qty=qty, unit_price=v.price))
        total += v.price * qty
    order.total = round(total, 2)
    session.add(order)
    session.flush()
    return order


def fulfil(session, order, conn, simulate=None):
    """Authorize + capture payment, reduce stock once, create shipping label. Failures set *_failed."""
    simulate = simulate or {}
    try:
        if order.payment_status != "captured":
            if not order.payment_id:
                order.payment_id = conn.payment.authorize(order.id, order.total, fail=simulate.get("payment"))["id"]
            conn.payment.capture(order.payment_id, fail=simulate.get("capture"))
            order.payment_status = "captured"
            for ln in order.lines:
                ln.variant.stock -= ln.qty
        order.tracking = conn.shipping.create_label(order.id, address(order.customer),
                                                    fail=simulate.get("shipping"))["tracking"]
        order.status, order.last_error = "confirmed", None
    except IntegrationError as e:
        order.status, order.last_error = f"{e.service}_failed", str(e)
        if e.service == "payment":
            order.payment_id = None
        JobLogger("shop").error("integration_failed", order_id=order.id, service=e.service,
                                cause=e.cause, detail=e.detail)
    session.commit()
    return order


def checkout(session, cart, customer, conn, simulate=None):
    order = create_order(session, cart, customer)
    issues = validate_order(validation_input(session, order))
    if issues:
        order.status, order.last_error = "rejected", "validation: " + ",".join(issues)
        JobLogger("shop").warning("order_rejected", order_id=order.id, reason=",".join(issues))
        session.commit()
        return order
    return fulfil(session, order, conn, simulate)


def order_out(o):
    return {"id": o.id, "status": o.status, "total": o.total, "tracking": o.tracking,
            "payment_status": o.payment_status, "last_error": o.last_error, "attempts": o.attempts,
            "lines": [{"sku": ln.variant.sku, "name": ln.variant.product.name, "qty": ln.qty,
                       "unit_price": ln.unit_price} for ln in o.lines]}
