"""Local incident policy simulator. All side effects are SQLite writes."""

import sqlite3
from contextlib import contextmanager

# Each rule authorizes one specific kind of simulated effect.
RULES = {
    "container_unhealthy": ("READY", "restart"),
    "airflow_failed": ("PENDING", "retry"),
    "data_drift": ("REVIEW", "investigate"),
}


class IncidentStore:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path, timeout=5)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
          CREATE TABLE IF NOT EXISTS incidents(
            id TEXT PRIMARY KEY, kind TEXT, target TEXT, evidence TEXT,
            action TEXT, status TEXT, deadline INTEGER);
          CREATE TABLE IF NOT EXISTS audit(
            seq INTEGER PRIMARY KEY, incident TEXT, ts INTEGER, actor TEXT, state TEXT);
          CREATE TABLE IF NOT EXISTS effects(
            incident TEXT PRIMARY KEY, action TEXT, target TEXT);
        """)

    def close(self):
        self.db.close()

    @contextmanager
    def transaction(self):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            yield

    def get(self, event):
        row = self.db.execute("SELECT * FROM incidents WHERE id=?", (event,)).fetchone()
        if row is None:
            raise KeyError(event)
        return dict(row)

    def _transition(self, event, state, now, actor):
        self.db.execute("UPDATE incidents SET status=? WHERE id=?", (state, event))
        self.db.execute(
            "INSERT INTO audit(incident,ts,actor,state) VALUES (?,?,?,?)",
            (event, now, actor, state),
        )
        return state

    def detect(self, event, kind, target, evidence, now):
        if not all(
            isinstance(x, str) and x.strip() for x in (event, kind, target, evidence)
        ):
            raise ValueError("Event, kind, target and evidence are required")
        state, action = RULES.get(kind, ("BLOCKED", "none"))
        with self.transaction():
            fresh = self.db.execute(
                "INSERT OR IGNORE INTO incidents VALUES (?,?,?,?,?,?,?)",
                (event, kind, target, evidence, action, state, now + 300),
            ).rowcount
            if fresh:
                return self._transition(event, state, now, "policy")
            previous = self.get(event)
            if (previous["kind"], previous["target"], previous["evidence"]) != (
                kind,
                target,
                evidence,
            ):
                raise ValueError("Event ID reused with different evidence")
            return previous["status"]

    def decide(self, event, reviewer, allow, now):
        if reviewer != "demo-operator":
            raise PermissionError("This simulation only accepts the demo reviewer")
        if type(allow) is not bool:
            raise ValueError("Use an explicit boolean")
        with self.transaction():
            row = self.get(event)
            if row["status"] != "PENDING":
                raise ValueError("No outstanding approval")
            if now >= row["deadline"]:
                return self._transition(event, "EXPIRED", now, "clock")
            return self._transition(
                event, "READY" if allow else "DENIED", now, reviewer
            )

    def execute(self, event, now, *, healthy):
        if type(healthy) is not bool:
            raise ValueError("Supply the simulated post-action health result")
        with self.transaction():
            row = self.get(event)
            if row["status"] != "READY":
                return row["status"]
            if now >= row["deadline"]:
                return self._transition(event, "EXPIRED", now, "clock")
            self.db.execute(
                "INSERT INTO effects VALUES (?,?,?)",
                (event, row["action"], row["target"]),
            )
            self._transition(event, "SIMULATED", now, "simulator")
            return self._transition(
                event, "RESOLVED" if healthy else "ESCALATED", now, "health-check"
            )

    def history(self, event):
        return [
            dict(row)
            for row in self.db.execute(
                "SELECT ts,actor,state FROM audit WHERE incident=? ORDER BY seq",
                (event,),
            )
        ]

    def effects(self):
        return [
            tuple(row)
            for row in self.db.execute(
                "SELECT incident,action,target FROM effects ORDER BY incident"
            )
        ]
