"""AI helper tools: product description drafts and inquiry reply drafts, both via the review queue."""
from ai.llm import MockLLM
from ai.review import ReviewQueue


def draft_product_description(product, queue: ReviewQueue, llm=None):
    llm = llm or MockLLM()
    return queue.submit("product_description", product["id"], llm.complete("product_description", product), llm.name)


def draft_inquiry_reply(inquiry, order, queue: ReviewQueue, llm=None):
    llm = llm or MockLLM()
    text = llm.complete("inquiry_reply", {"inquiry": inquiry, "order": order})
    return queue.submit("inquiry_reply", order["id"] if order else None, text, llm.name)
