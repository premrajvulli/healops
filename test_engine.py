import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from engine import IncidentStore


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.store = IncidentStore()
        self.addCleanup(self.store.close)
        self.store.detect("a", "airflow_failed", "load", "timeout", 0)

    def test_pending_cannot_execute(self):
        self.assertEqual(self.store.execute("a", 1, healthy=True), "PENDING")
        self.assertFalse(self.store.effects())

    def test_operator_approval(self):
        with self.assertRaises(PermissionError):
            self.store.decide("a", "viewer", True, 1)
        self.store.decide("a", "demo-operator", True, 2)
        self.assertEqual(self.store.execute("a", 3, healthy=True), "RESOLVED")
        self.assertEqual(self.store.effects(), [("a", "retry", "load")])

    def test_denied_is_final(self):
        self.store.decide("a", "demo-operator", False, 3)
        with self.assertRaises(ValueError):
            self.store.decide("a", "demo-operator", True, 4)
        self.assertEqual(self.store.execute("a", 5, healthy=True), "DENIED")
        self.assertFalse(self.store.effects())

    def test_duplicate_does_not_extend_deadline(self):
        self.store.detect("a", "airflow_failed", "load", "timeout", 299)
        self.assertEqual(self.store.decide("a", "demo-operator", True, 300), "EXPIRED")
        self.assertEqual(len(self.store.history("a")), 2)

    def test_timeout_after_approval(self):
        self.store.decide("a", "demo-operator", True, 1)
        self.assertEqual(self.store.execute("a", 300, healthy=True), "EXPIRED")
        self.assertFalse(self.store.effects())

    def test_event_collision(self):
        with self.assertRaises(ValueError):
            self.store.detect("a", "airflow_failed", "other", "timeout", 2)

    def test_review_and_unknown_do_nothing(self):
        for kind, state in [("data_drift", "REVIEW"), ("unknown", "BLOCKED")]:
            self.store.detect(kind, kind, "demo", "sample", 0)
            self.assertEqual(self.store.execute(kind, 1, healthy=True), state)
        self.assertFalse(self.store.effects())

    def test_failed_health_requires_escalation(self):
        self.store.detect("b", "container_unhealthy", "api", "down", 0)
        self.store.execute("b", 1, healthy=False)
        self.assertEqual(self.store.execute("b", 2, healthy=True), "ESCALATED")
        self.assertEqual(len(self.store.effects()), 1)

    def test_concurrent_workers_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.db"
            db = IncidentStore(path)
            db.detect("b", "container_unhealthy", "api", "down", 0)
            db.close()

            def worker(n):
                store = IncidentStore(path)
                try:
                    return store.execute("b", n, healthy=True)
                finally:
                    store.close()

            with ThreadPoolExecutor(max_workers=4) as pool:
                self.assertEqual(list(pool.map(worker, range(1, 9))), ["RESOLVED"] * 8)
            reopened = IncidentStore(path)
            try:
                self.assertEqual(reopened.effects(), [("b", "restart", "api")])
                self.assertEqual(
                    [x["state"] for x in reopened.history("b")],
                    ["READY", "SIMULATED", "RESOLVED"],
                )
            finally:
                reopened.close()
