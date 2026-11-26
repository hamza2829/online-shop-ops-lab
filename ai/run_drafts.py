"""Draft descriptions for all products and replies for sample inquiries into the review queue."""
import json

from ai.tools import draft_inquiry_reply, draft_product_description
from ai.review import ReviewQueue
from ai.evaluate import DATA
from automation.joblog import report_dir
from shop.catalog import catalog


def main():
    q = ReviewQueue(report_dir() / "review_queue.json")
    for p in catalog():
        draft_product_description(p, q)
    for c in json.loads(DATA.read_text())[:5]:
        draft_inquiry_reply(c["inquiry"], c.get("order"), q)
    print(f"{len(q.pending())} drafts pending review, {len(q.usable())} usable")


if __name__ == "__main__":
    main()
