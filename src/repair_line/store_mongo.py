"""MongoDB: what was said, the JSON made from it, and why each decision was taken."""

from datetime import UTC, datetime

from pymongo import MongoClient

from . import settings


class CallLog:
    def __init__(self, url: str = settings.MONGO_URL, name: str = settings.MONGO_DB):
        self.db = MongoClient(url, serverSelectionTimeoutMS=4000)[name]

    def clear(self) -> None:
        for name in ("transcripts", "extractions", "decisions"):
            self.db[name].drop()
        self.db.decisions.create_index([("needs_human", 1), ("urgent", -1)])

    def save_transcript(self, run_id: str, visit: dict, turns: list[dict], status: str) -> None:
        self.db.transcripts.insert_one({
            "run_id": run_id, "visit_id": visit["id"], "customer": visit["customer"],
            "status": status, "turns": turns, "at": datetime.now(UTC),
        })

    def save_extraction(self, run_id: str, visit_id: str, said: str, result: dict) -> None:
        self.db.extractions.insert_one({
            "run_id": run_id, "visit_id": visit_id, "said": said, "json": result,
            "at": datetime.now(UTC),
        })

    def save_decision(self, run_id: str, visit_id: str, decision: str, reason: str,
                      kind: str | None = None, needs_human=False, urgent=False) -> None:
        self.db.decisions.insert_one({
            "run_id": run_id, "visit_id": visit_id, "decision": decision, "reason": reason,
            "kind": kind, "needs_human": needs_human, "urgent": urgent, "at": datetime.now(UTC),
        })

    def cases_for_humans(self, run_id: str | None = None) -> list[dict]:
        """The query from the task: every case that was sent to a human, urgent ones first."""
        wanted = {"needs_human": True} | ({"run_id": run_id} if run_id else {})
        return list(self.db.decisions.find(wanted, {"_id": 0, "at": 0}).sort(
            [("urgent", -1), ("visit_id", 1)]))
