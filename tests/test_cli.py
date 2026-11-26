from ai import evaluate
from automation import invoices, reports, retry_queue, validation


def test_job_entrypoints_run(db, make_order, mocks):
    make_order()
    make_order(simulate={"shipping": "error"})
    assert validation.main([])["checked"] == 0
    assert len(invoices.main([])) >= 1
    assert reports.main(["daily"])["orders"] >= 2
    assert isinstance(reports.main(["low-stock"]), list)
    assert retry_queue.main([])["recovered"] == 1


def test_evaluate_entrypoint():
    assert evaluate.main([])["cases"] == 30
