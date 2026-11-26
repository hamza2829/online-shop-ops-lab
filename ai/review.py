"""Human review queue: AI drafts are never used until a reviewer approves them."""
import json
from datetime import datetime, timezone
from pathlib import Path


class ReviewQueue:
    def __init__(self, path):
        self.path = Path(path)
        self.items = json.loads(self.path.read_text()) if self.path.exists() else []

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.items, indent=2))

    def submit(self, kind, ref, draft, model):
        item = {"id": len(self.items) + 1, "kind": kind, "ref": ref, "draft": draft, "model": model,
                "status": "pending_review", "final": None, "reviewer": None,
                "created_at": datetime.now(timezone.utc).isoformat()}
        self.items.append(item)
        self.save()
        return item

    def _get(self, item_id):
        return next(i for i in self.items if i["id"] == item_id)

    def approve(self, item_id, reviewer, edited=None):
        i = self._get(item_id)
        i.update(status="approved", reviewer=reviewer, final=edited or i["draft"])
        self.save()
        return i

    def reject(self, item_id, reviewer, reason):
        i = self._get(item_id)
        i.update(status="rejected", reviewer=reviewer, reason=reason)
        self.save()
        return i

    def pending(self):
        return [i for i in self.items if i["status"] == "pending_review"]

    def usable(self, kind=None):
        """Only approved items may be published or sent."""
        return [i for i in self.items if i["status"] == "approved" and (kind is None or i["kind"] == kind)]
