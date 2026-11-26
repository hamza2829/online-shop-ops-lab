"""Create a deterministic batch of SYNTHETIC orders through the real checkout flow (some with injected failures)."""
import argparse
import json
import random

from automation.joblog import report_dir
from integrations.connectors import default_connectors
from shop import services
from shop.db import Session, Variant, init_db

CITIES = [("Berlin", "10115", "DE"), ("Munich", "80331", "DE"), ("Vienna", "1010", "AT"), ("Zurich", "8001", "CH")]
FAULTS = [None] * 10 + [{"payment": "error"}, {"shipping": "error"}, {"payment": "flaky"}, {"shipping": "flaky"}]


def run(n=24, seed=3):
    rng, conn, result = random.Random(seed), default_connectors(), {}
    with Session() as s:
        skus = [v.id for v in s.query(Variant).filter(Variant.stock > 2).order_by(Variant.id)]
        for i in range(n):
            city, zip_, country = rng.choice(CITIES)
            email = "buyer@mailinator.com" if i % 11 == 7 else f"customer{i:03d}@example.com"
            cart = {rng.choice(skus): 1}
            o = services.checkout(s, cart, {"name": f"Customer {i:03d}", "email": email, "street": f"Teststr. {i + 1}",
                                            "zip": zip_, "city": city, "country": country}, conn, rng.choice(FAULTS))
            result[o.status] = result.get(o.status, 0) + 1
    (report_dir() / "demo_orders.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result))
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--n", type=int, default=24)
    a = p.parse_args(argv)
    init_db()
    return run(a.n)


if __name__ == "__main__":
    main()
