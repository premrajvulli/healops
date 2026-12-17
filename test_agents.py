import unittest

from agents import Command, config, decision, workflow
from engine import IncidentStore
from evaluate import evaluate


class GraphTests(unittest.TestCase):
    def setUp(self):
        self.store = IncidentStore()
        self.addCleanup(self.store.close)
        self.payload = {
            "event": "e",
            "kind": "airflow_failed",
            "target": "daily-load",
            "evidence": "private synthetic marker",
            "healthy": True,
            "now": 0,
        }

    def test_evaluation(self):
        result = evaluate()
        for k in ("correct_review", "correct_book", "correct_state"):
            self.assertEqual(result[k], result["cases"])
        self.assertEqual(result["wrong_effects"] + result["premature_effects"], 0)

    def test_late_resume(self):
        now = [0]
        graph = workflow(self.store, clock=lambda: now[0])
        graph.invoke(self.payload, config("e"))
        now[0] = 300
        result = graph.invoke(decision("e", True), config("e"))
        self.assertEqual(result["status"], "EXPIRED")
        self.assertFalse(self.store.effects())

    def test_wrong_incident(self):
        graph = workflow(self.store)
        graph.invoke(self.payload, config("e"))
        with self.assertRaises(ValueError):
            graph.invoke(decision("x", True), config("e"))
        self.assertFalse(self.store.effects())

    def test_untrusted_reviewer(self):
        graph = workflow(self.store)
        graph.invoke(self.payload, config("e"))
        bad = Command(resume={"event": "e", "allow": True, "actor": "viewer"})
        with self.assertRaises(PermissionError):
            graph.invoke(bad, config("e"))
        self.assertFalse(self.store.effects())

    def test_advisor_boundary(self):
        seen = []

        def timeout(*args):
            seen.extend(args)
            raise TimeoutError()

        graph = workflow(self.store, advisor=timeout)
        result = graph.invoke(self.payload, config("e"))
        self.assertNotIn("private synthetic marker", str(seen))
        self.assertEqual(result["hint"], result["diagnosis"])
        self.assertIn("__interrupt__", result)
        self.assertFalse(self.store.effects())


class LocalAdvisorContract(unittest.TestCase):
    """No GPU required. Inspect the actual request sent to a stub transport."""

    def test_response_and_endpoint(self):
        import json
        from unittest.mock import patch

        from agents import local_model

        with patch("agents.HTTPConnection") as transport:
            client = transport.return_value
            response = client.getresponse.return_value
            response.status = 200
            response.read.return_value = (
                b'{"choices":[{"message":{"content":"Check the probe."}}]}'
            )
            self.assertEqual(
                local_model("container_unhealthy", "Check logs."), "Check the probe."
            )
            transport.assert_called_once_with("127.0.0.1", 8000, timeout=12)
            method, path, body, _ = client.request.call_args.args
            self.assertEqual((method, path), ("POST", "/v1/chat/completions"))
            self.assertEqual(json.loads(body)["model"], "Qwen/Qwen3-8B")
            client.close.assert_called_once()

    def test_provider_error_falls_back_to_runbook(self):
        from unittest.mock import patch

        from agents import local_model

        store = IncidentStore()
        self.addCleanup(store.close)
        with patch("agents.HTTPConnection") as transport:
            transport.return_value.getresponse.return_value.status = 503
            result = workflow(store, local_model).invoke(
                {
                    "event": "offline",
                    "kind": "data_drift",
                    "target": "risk-score",
                    "evidence": "invented",
                    "now": 0,
                    "healthy": True,
                },
                config("offline"),
            )
            self.assertEqual(result["diagnosis"], result["hint"])
            self.assertEqual(result["status"], "REVIEW")
            self.assertFalse(store.effects())
