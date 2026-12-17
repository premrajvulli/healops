"""Run a deterministic five-event drill on an in-memory database."""

from engine import IncidentStore

EVENTS = [
    ("E1", "container_unhealthy", "search-api", "three failed probes"),
    ("E2", "airflow_failed", "daily-load", "source unavailable"),
    ("E3", "data_drift", "risk-score", "feature distribution shifted"),
    ("E4", "unknown", "billing", "unclassified signal"),
    ("E5", "container_unhealthy", "catalog", "probe timeout"),
]


def run():
    store = IncidentStore()
    try:
        for event in EVENTS:
            key = event[0]
            store.detect(*event, now=0)
            store.detect(*event, now=1)  # Duplicate delivery
            if key == "E2":
                assert store.execute(key, 2, healthy=True) == "PENDING"
                store.decide(key, "demo-operator", True, 10)
            store.execute(key, 12, healthy=key != "E5")
            store.execute(key, 13, healthy=True)  # Replay cannot override escalation
            states = " -> ".join(x["state"] for x in store.history(key))
            print(key, event[2], states)
        print("Simulated effects:", len(store.effects()))
    finally:
        store.close()


if __name__ == "__main__":
    run()
