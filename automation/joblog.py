"""Structured JSON-lines logging for jobs, shop and integrations."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def log_dir():
    d = Path(os.getenv("LOG_DIR", ROOT / "logs"))
    d.mkdir(parents=True, exist_ok=True)
    return d


def report_dir():
    d = Path(os.getenv("REPORT_DIR", ROOT / "reports"))
    d.mkdir(parents=True, exist_ok=True)
    return d


class JobLogger:
    def __init__(self, job):
        self.job = job
        self.path = log_dir() / f"{job}.log"

    def log(self, level, event, **fields):
        rec = {"ts": datetime.now(timezone.utc).isoformat(), "job": self.job, "level": level, "event": event, **fields}
        with self.path.open("a") as fh:
            fh.write(json.dumps(rec, default=str) + "\n")
        return rec

    def info(self, event, **f):
        return self.log("info", event, **f)

    def warning(self, event, **f):
        return self.log("warning", event, **f)

    def error(self, event, **f):
        return self.log("error", event, **f)


def read_logs(directory=None):
    out = []
    for f in sorted(Path(directory or log_dir()).glob("*.log")):
        for line in f.read_text().splitlines():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out
