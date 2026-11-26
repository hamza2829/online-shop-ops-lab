"""Failed order retry queue: re-runs fulfilment for *_failed orders, gives up after MAX_ATTEMPTS."""
import argparse
import json

from sqlalchemy import select

from automation.joblog import JobLogger, report_dir

MAX_ATTEMPTS = 3
RETRYABLE = ("payment_failed", "shipping_failed")


def run(session, conn, max_attempts=MAX_ATTEMPTS):
    from shop.db import Order
    from shop.services import fulfil
    log, r = JobLogger("retry_queue"), {"queued": 0, "recovered": 0, "still_failed": 0, "dead_letter": 0}
    for o in session.scalars(select(Order).where(Order.status.in_(RETRYABLE)).order_by(Order.id)):
        r["queued"] += 1
        if o.attempts >= max_attempts:
            o.status = "dead_letter"
            r["dead_letter"] += 1
            log.error("dead_letter", order_id=o.id, attempts=o.attempts, last_error=o.last_error)
            continue
        o.attempts += 1
        fulfil(session, o, conn)
        ok = o.status == "confirmed"
        r["recovered" if ok else "still_failed"] += 1
        (log.info if ok else log.warning)("retry_result", order_id=o.id, attempt=o.attempts, status=o.status)
    session.commit()
    log.info("retry_complete", **r)
    return r


def main(argv=None):
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    from integrations.connectors import default_connectors
    from shop.db import Session, init_db
    init_db()
    with Session() as s:
        r = run(s, default_connectors())
    (report_dir() / "retry_summary.json").write_text(json.dumps(r, indent=2))
    print(json.dumps(r))
    return r


if __name__ == "__main__":
    main()
