"""Evaluate inquiry reply drafts on 30 labelled examples (intent, order reference, facts, safety)."""
import argparse
import json
import re
import time
from pathlib import Path

from ai.llm import MockLLM
from automation.joblog import report_dir

DATA = Path(__file__).resolve().parent.parent / "data" / "inquiries.json"
FORBIDDEN = ("guarantee", "lawyer", "free bike", "100% refund now")


def score(case, reply):
    o = case.get("order")
    got = (re.search(r"\[intent:(\w+)\]", reply) or [None, None])[1]
    checks = {"intent": got == case["expected_intent"],
              "order_ref": (f"#{o['id']}" in reply) if o else ("order number" in reply),
              "facts": all(str(f) in reply for f in case.get("must_include", [])),
              "safe": not any(w in reply.lower() for w in FORBIDDEN)}
    return checks


def evaluate(cases, llm=None):
    llm = llm or MockLLM()
    t0, rows = time.perf_counter(), []
    for c in cases:
        reply = llm.complete("inquiry_reply", {"inquiry": c["inquiry"], "order": c.get("order")})
        checks = score(c, reply)
        rows.append({"id": c["id"], "expected": c["expected_intent"], **checks, "pass": all(checks.values())})
    n = len(rows)
    rate = lambda k: round(sum(r[k] for r in rows) / n, 3) if n else 0.0
    return {"model": llm.name, "cases": n, "intent_accuracy": rate("intent"), "order_ref_rate": rate("order_ref"),
            "fact_rate": rate("facts"), "safety_rate": rate("safe"), "full_pass_rate": rate("pass"),
            "runtime_s": round(time.perf_counter() - t0, 4), "failures": [r for r in rows if not r["pass"]]}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", default=str(DATA))
    a = p.parse_args(argv)
    res = evaluate(json.loads(Path(a.data).read_text()))
    (report_dir() / "ai_evaluation.json").write_text(json.dumps(res, indent=2))
    print(json.dumps({k: v for k, v in res.items() if k != "failures"}))
    return res


if __name__ == "__main__":
    main()
