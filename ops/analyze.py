"""Error analysis: read structured logs and group failures by cause (payment, shipping, stock, validation)."""
import argparse
import json
from collections import Counter, defaultdict

from automation.joblog import read_logs, report_dir

RUNBOOK = {"payment": "docs/runbook.md#1-payment-provider-failures", "shipping": "docs/runbook.md#2-shipping-label-failures",
           "stock": "docs/runbook.md#3-stock-mismatch-or-oversell", "validation": "docs/runbook.md#4-order-validation-rejections",
           "sync": "docs/runbook.md#5-warehouse-sync-errors"}


def category(rec):
    if rec.get("service") in ("payment", "shipping"):
        return rec["service"]
    ev, reason = rec.get("event", ""), " ".join(map(str, rec.get("issues", []))) + str(rec.get("reason", ""))
    if ev == "low_stock" or "insufficient_stock" in reason or ev == "unknown_sku":
        return "stock"
    if ev == "order_rejected":
        return "validation"
    if rec.get("job") == "sync" and rec.get("level") != "info":
        return "sync"
    return "other"


def analyze(records):
    failures = [r for r in records if r.get("level") in ("warning", "error")]
    groups, causes = Counter(), defaultdict(Counter)
    for r in failures:
        c = category(r)
        groups[c] += 1
        causes[c][r.get("cause") or r.get("event")] += 1
    return {"records": len(records), "failures": len(failures), "by_category": dict(groups.most_common()),
            "top_causes": {k: dict(v.most_common(5)) for k, v in causes.items()},
            "runbook": {k: RUNBOOK.get(k) for k in groups}}


def to_markdown(res):
    lines = ["# Error analysis", "", f"Log records: {res['records']} | Failures: {res['failures']}", "",
             "| Category | Count | Top causes | Runbook |", "|---|---|---|---|"]
    for cat, n in res["by_category"].items():
        causes = ", ".join(f"{k} ({v})" for k, v in res["top_causes"][cat].items())
        lines.append(f"| {cat} | {n} | {causes} | {res['runbook'][cat] or '-'} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--logs", default=None)
    res = analyze(read_logs(p.parse_args(argv).logs))
    out = report_dir()
    (out / "error_analysis.json").write_text(json.dumps(res, indent=2))
    (out / "error_analysis.md").write_text(to_markdown(res))
    print(json.dumps(res["by_category"]))
    return res


if __name__ == "__main__":
    main()
