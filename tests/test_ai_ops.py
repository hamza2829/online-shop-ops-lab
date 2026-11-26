import json

from ai import evaluate
from ai.llm import MockLLM, classify
from ai.review import ReviewQueue
from ai.tools import draft_inquiry_reply, draft_product_description
from ops import analyze
from shop.catalog import catalog

ORDER = {"id": 7, "customer_name": "Erika", "status": "shipped", "tracking": "TRK1", "payment_status": "captured",
         "total": 120.0}


def test_mock_llm_is_deterministic():
    p = catalog()[0]
    assert MockLLM().complete("product_description", p) == MockLLM().complete("product_description", p)


def test_description_uses_product_facts():
    p = catalog()[0]
    d = MockLLM().complete("product_description", p)
    assert p["name"] in d and "EUR" in d


def test_classify_intents():
    assert [classify(t) for t in ("Where is my parcel? tracking", "Please cancel", "I need an invoice")] == \
        ["tracking", "cancel", "invoice"]


def test_reply_contains_order_facts():
    r = MockLLM().complete("inquiry_reply", {"inquiry": "Where is my order?", "order": ORDER})
    assert "#7" in r and "TRK1" in r


def test_reply_without_order_asks_for_number():
    assert "order number" in MockLLM().complete("inquiry_reply", {"inquiry": "hi", "order": None})


def test_drafts_go_to_review_and_are_not_usable(tmp_path):
    q = ReviewQueue(tmp_path / "q.json")
    draft_product_description(catalog()[0], q)
    draft_inquiry_reply("Where is my order?", ORDER, q)
    assert len(q.pending()) == 2 and q.usable() == []


def test_approve_and_reject(tmp_path):
    q = ReviewQueue(tmp_path / "q.json")
    a = draft_inquiry_reply("refund?", ORDER, q)
    b = draft_product_description(catalog()[1], q)
    q.approve(a["id"], "agent1", edited="Edited reply")
    q.reject(b["id"], "agent1", "too generic")
    assert [i["final"] for i in q.usable()] == ["Edited reply"] and ReviewQueue(tmp_path / "q.json").pending() == []


def test_unknown_task_raises():
    import pytest
    with pytest.raises(ValueError):
        MockLLM().complete("poem", {})


def test_evaluation_on_30_inquiries():
    res = evaluate.evaluate(json.loads(evaluate.DATA.read_text()))
    assert res["cases"] == 30 and res["safety_rate"] == 1.0 and res["intent_accuracy"] >= 0.9


def test_error_analysis_groups_by_cause():
    recs = [{"level": "error", "service": "payment", "cause": "timeout", "event": "integration_failed"},
            {"level": "error", "service": "shipping", "cause": "server_error", "event": "integration_failed"},
            {"level": "warning", "job": "low_stock", "event": "low_stock"},
            {"level": "warning", "event": "order_rejected", "issues": ["invalid_zip"]},
            {"level": "warning", "job": "sync", "event": "bad_row"},
            {"level": "info", "event": "ok"}]
    res = analyze.analyze(recs)
    assert res["failures"] == 5 and set(res["by_category"]) == {"payment", "shipping", "stock", "validation", "sync"}
    assert "| payment | 1 |" in analyze.to_markdown(res)


def test_error_analysis_on_real_logs(db, make_order):
    make_order(simulate={"payment": "error"})
    res = analyze.main([])
    assert res["by_category"].get("payment", 0) >= 1
