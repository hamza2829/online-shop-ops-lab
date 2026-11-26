# Online Shop Ops Lab

A small **synthetic** e-bike online shop with mock integrations, internal process automation and AI helper tools. Portfolio project for an IT and e-commerce working student role.

```mermaid
flowchart LR
  FE[HTML/CSS/JS frontend] --> API[shop/ FastAPI]
  API --> DB[(PostgreSQL)]
  API --> PC[connectors<br/>timeouts + retries]
  PC --> PAY[mock payment]
  PC --> SHIP[mock shipping]
  PC --> WH[mock warehouse]
  WH --> SYNC[sync job<br/>stock + prices]
  SYNC --> DB
  DB --> JOBS[automation/<br/>validation, invoices PDF,<br/>daily report, low stock, retry queue]
  DB --> AI[ai/ MockLLM drafts] --> RQ[human review queue]
  JOBS & API & SYNC --> LOGS[JSON-lines logs] --> OPS[ops/ error analysis + runbook]
```

## Run (GitHub Actions does all of this)

```bash
pip install -r requirements.txt && python -m playwright install chromium
pytest --cov                       # starts mock servers and the shop in-process
python -m integrations.sync        # warehouse sync
python -m automation.reports daily # and the other jobs in automation/
```

## Results (measured in GitHub Actions)

<!-- RESULTS:START -->
Filled from the CI artifacts by `ops/update_readme.py`. Values measured locally before CI on the same data:
| Metric | Value |
|---|---|
| Warehouse export rows | 63 (16 stock changes, 11 price changes, 2 bad rows, 1 unknown SKU) |
| AI eval, 30 inquiries (MockLLM) | intent 0.933, facts 0.967, order reference 1.0, safety 1.0, full pass 0.933 |
<!-- RESULTS:END -->

## Honest notes

- **All data is synthetic**: products, customers, orders and the warehouse export are generated.
- **Integrations are mock servers** written for this project. No real payment provider, carrier or warehouse is called.
- **The LLM is a deterministic mock** (templates and keyword intent rules, no API key). The interface allows a real model to be plugged in, and all drafts need human approval.
- This is **not** a real shop system and is not based on Shopify, WooCommerce or Shopware.
- The AI evaluation uses 30 hand-written examples. The 2 misses are inquiries that mix two intents.
