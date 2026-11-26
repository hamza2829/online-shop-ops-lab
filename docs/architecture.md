# Design notes

- **shop/** FastAPI with SQLAlchemy. PostgreSQL in CI, SQLite locally. Checkout logic lives in `shop/services.py` so the API and the retry job share it.
- **integrations/** Mock servers are separate FastAPI apps. Connectors use timeouts, retries with exponential backoff for 5xx, timeouts and connection errors, and fail fast on 4xx.
- **automation/** Each job is a function plus a CLI entry point and writes JSON-lines logs to `logs/<job>.log`.
- **ai/** `LLM` is a protocol. `MockLLM` is deterministic; a real model only has to implement `complete(task, context)`. Every draft goes into `ReviewQueue`; only approved items are usable.
- **ops/** reads all logs and groups failures by cause.
