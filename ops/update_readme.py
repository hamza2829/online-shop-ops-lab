"""Write measured numbers from CI reports into the README results block."""
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(d, name):
    f = Path(d) / name
    return json.loads(f.read_text()) if f.exists() else {}


def main(reports=ROOT / "reports"):
    d = Path(reports)
    junit = ET.parse(d / "junit.xml").getroot()
    suite = junit if junit.tag == "testsuite" else junit[0]
    tests, fails = int(suite.get("tests")), int(suite.get("failures")) + int(suite.get("errors"))
    cov = float(ET.parse(d / "coverage.xml").getroot().get("line-rate")) * 100
    sync, ai, orders, err = load(d, "sync_summary.json"), load(d, "ai_evaluation.json"), load(d, "demo_orders.json"), load(d, "error_analysis.json")
    retry = load(d, "retry_summary.json")
    rows = [("pytest tests (incl. Playwright smoke)", f"{tests - fails} passed of {tests}"),
            ("Pytest runtime", f"{float(suite.get('time')):.1f} s"), ("Backend line coverage", f"{cov:.1f} %"),
            ("Sync: rows / stock changes / price changes", f"{sync.get('rows')} / {sync.get('stock_changes')} / {sync.get('price_changes')}"),
            ("Sync: bad rows / unknown SKUs", f"{sync.get('bad_rows')} / {sync.get('unknown_skus')}"),
            ("Demo orders by status", ", ".join(f"{k} {v}" for k, v in orders.items())),
            ("Retry queue recovered", f"{retry.get('recovered')} of {retry.get('queued')}"),
            ("Logged failures grouped", ", ".join(f"{k} {v}" for k, v in err.get("by_category", {}).items())),
            ("AI eval (30 inquiries): intent / facts / full pass", f"{ai.get('intent_accuracy')} / {ai.get('fact_rate')} / {ai.get('full_pass_rate')}")]
    table = "\n".join(["| Metric | Value |", "|---|---|"] + [f"| {k} | {v} |" for k, v in rows])
    readme = ROOT / "README.md"
    readme.write_text(re.sub(r"<!-- RESULTS:START -->.*<!-- RESULTS:END -->",
                             f"<!-- RESULTS:START -->\n{table}\n<!-- RESULTS:END -->", readme.read_text(), flags=re.S))
    print(table)


if __name__ == "__main__":
    main(*sys.argv[1:])
