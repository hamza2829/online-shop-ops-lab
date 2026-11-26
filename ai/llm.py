"""LLM interface. MockLLM is deterministic (no keys, no network). A real model implements the same protocol."""
import hashlib
import re
from typing import Protocol


class LLM(Protocol):
    name: str

    def complete(self, task: str, context: dict) -> str: ...


INTENTS = [
    ("cancel", ("cancel", "storn", "don't want", "do not want")),
    ("return", ("return", "refund", "send back", "money back")),
    ("damaged", ("damaged", "broken", "scratch", "defect")),
    ("tracking", ("where is", "tracking", "track", "not arrived", "delivery", "shipped")),
    ("invoice", ("invoice", "receipt", "bill", "vat")),
    ("payment", ("payment", "charged", "card", "paid")),
]


def classify(text):
    t = text.lower()
    for intent, words in INTENTS:
        if any(w in t for w in words):
            return intent
    return "other"


class MockLLM:
    """Template-based, deterministic stand-in for a hosted model."""
    name = "mock-llm-v1"

    def complete(self, task, context):
        if task == "product_description":
            return self._product(context)
        if task == "inquiry_reply":
            return self._reply(context)
        raise ValueError(f"unknown task {task}")

    def _product(self, p):
        pick = int(hashlib.sha1(p["name"].encode()).hexdigest(), 16) % 3
        opener = ["Meet the", "Discover the", "Ride further with the"][pick]
        price = min(v["price"] for v in p["variants"])
        sizes = ", ".join(v["label"] for v in p["variants"])
        facts = " ".join(re.findall(r"[^.]+\.", p.get("description", "")))
        return (f"{opener} {p['name']}. {facts} Available in: {sizes}. Starting at {price:.2f} EUR. "
                f"Category: {p['category']}.").replace("  ", " ")

    def _reply(self, c):
        o, intent = c.get("order"), classify(c["inquiry"])
        name = (o or {}).get("customer_name", "customer")
        if not o:
            return (f"Dear {name}, thank you for your message. We could not find an order with that number. "
                    "Please send us your order number so we can help. [intent:other]")
        ref = f"order #{o['id']}"
        body = {
            "tracking": f"your {ref} has status '{o['status']}'" + (f", tracking number {o['tracking']}." if o.get("tracking") else ". It has not been shipped yet."),
            "return": f"you can return {ref} within 30 days. We will send you a return label for {ref}.",
            "cancel": f"we have noted your cancellation request for {ref} (status '{o['status']}'). A colleague will confirm it.",
            "invoice": f"the invoice for {ref} (total {o['total']:.2f} EUR) is attached to your account.",
            "damaged": f"we are sorry that items in {ref} arrived damaged. Please send us photos and we will arrange a replacement.",
            "payment": f"the payment for {ref} has status '{o.get('payment_status') or 'pending'}' over {o['total']:.2f} EUR.",
            "other": f"thank you for your message about {ref}. A colleague will get back to you.",
        }[intent]
        return f"Dear {name}, {body} Kind regards, Volt Bikes support [intent:{intent}]"
