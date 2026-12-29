"""Operational telemetry, privacy, readiness, and list pagination."""
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import operations, store
from app.main import create_app


class OperationsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "metrics.sqlite"
        self.client = TestClient(create_app(self.path))
        self.addCleanup(self.client.close)
        self.analyst = self.login("analyst")
        self.reviewer = self.login("reviewer")

    def login(self, username):
        auth = self.client.post("/v1/auth/login", json={
            "username": username, "password": username + "-demo",
        }).json()
        return {"Authorization": "Bearer " + auth["access_token"]}

    def test_access_and_empty_metrics(self):
        self.assertEqual(self.client.get("/v1/metrics").status_code, 401)
        self.assertEqual(self.client.get("/v1/metrics", headers=self.analyst).status_code, 403)
        report = self.client.get("/v1/metrics", headers=self.login("admin"))
        self.assertEqual(report.status_code, 200)
        self.assertEqual(report.headers["cache-control"], "no-store")
        data = report.json()
        self.assertEqual(data["blocked_requests"], 2)
        self.assertEqual(data["blocked_by_status"], {"401": 1, "403": 1})
        self.assertIsNone(data["acceptance_rate"])
        self.assertEqual(data["groups"], [])

    @patch.dict(os.environ, MODEL_MODE="rules")
    def test_metrics_idempotency_and_logs(self):
        sid = self.client.post("/v1/snapshots", headers=self.analyst, json={}).json()["id"]
        with self.assertLogs(operations.LOG, level="INFO") as capture:
            for key, prompt in (("one", "sales private-prompt"), ("one", "sales private-prompt"),
                                ("two", "ambiguous")):
                run = self.client.post("/v1/runs", json={"snapshot_id": sid, "request": prompt},
                                       headers={**self.analyst, "Idempotency-Key": key}).json()
                if key == "one":
                    sales = run
            for proposal, decision in zip(sales["proposals"], ("approve", "reject")):
                result = self.client.post("/v1/proposals/" + proposal["id"] + "/decision",
                                          json={"decision": decision, "reason": "private-reason",
                                                "proposal_version": 1}, headers=self.reviewer)
                self.assertEqual(result.status_code, 200)
            pid = sales["proposals"][0]["id"]
            for _ in range(2):
                result = self.client.post("/v1/proposals/" + pid + "/apply", json={},
                                          headers={**self.reviewer, "Idempotency-Key": "private-key"})
                self.assertEqual(result.status_code, 200)
            self.client.get("/v1/runs/private-label?secret=hidden", headers=self.reviewer)
        events = [json.loads(r.getMessage()) for r in capture.records]
        self.assertEqual(events[0]["run_id"], sales["id"])
        self.assertEqual(events[-2]["proposal_id"], pid)
        report = self.client.get("/v1/metrics", headers=self.reviewer).json()
        for private in ("private-", "hidden", self.reviewer["Authorization"][7:], sid):
            self.assertNotIn(private, json.dumps([events, report]))
        self.assertEqual((report["runs"], report["completed"], report["clarifications"]), (2, 1, 1))
        self.assertEqual((report["approved"], report["rejected"], report["applied"]), (1, 1, 1))
        self.assertEqual(report["acceptance_rate"], .5)
        self.assertEqual(report["findings"], len(sales["findings"]))
        self.assertEqual(report["groups"][0]["p95_ms"], sales["latency_ms"])
        self.assertEqual(sum(report["groups"][0]["histogram"].values()), 1)

    def test_latency_buckets_and_fallback(self):
        sid = self.client.post("/v1/snapshots", headers=self.analyst, json={}).json()["id"]
        with store.transaction(self.path, write=True) as conn:
            for duration in (5000, 100, 99, 1000):
                row = {"latency_ms": duration, "mode": "rules_fallback", "workflow": "sales",
                       "status": "completed", "findings": []}
                conn.execute("INSERT INTO runs VALUES(?,?,?,?,?)",
                             (store.new_id(), sid, "analyst", store.encode(row), store.now()))
        report = self.client.get("/v1/metrics", headers=self.reviewer).json()
        self.assertEqual(report["fallbacks"], 4)
        group, = report["groups"]
        self.assertEqual((group["p50_ms"], group["p95_ms"]), (100, 5000))
        self.assertEqual(list(group["histogram"].values()), [1, 1, 1, 1])

    @patch.dict(os.environ, MODEL_MODE="rules")
    def test_pages_and_run_scoped_counts(self):
        sid = self.client.post("/v1/snapshots", headers=self.analyst, json={}).json()["id"]
        run = self.client.post("/v1/runs", json={"snapshot_id": sid, "request": "sales"},
                               headers={**self.analyst, "Idempotency-Key": "test"}).json()
        with store.transaction(self.path, write=True) as conn:
            for _ in range(1001):
                store.audit(conn, "analyst", "login", "analyst")
        url = "/v1/audit?run_id=" + run["id"]
        scoped = self.client.get(url, headers=self.reviewer)
        self.assertEqual(scoped.headers["X-Total-Count"], "1")
        self.assertEqual(scoped.json()[0]["object_id"], run["id"])
        for url in ("/v1/audit", "/v1/proposals"):
            first = self.client.get(url + "?limit=1", headers=self.reviewer)
            second = self.client.get(url + "?limit=1&offset=1", headers=self.reviewer)
            self.assertGreater(int(first.headers["X-Total-Count"]), 1)
            self.assertNotEqual(first.json()[0]["id"], second.json()[0]["id"])
            for invalid in ("limit=0", "limit=1001", "offset=-1"):
                self.assertEqual(self.client.get(url + "?" + invalid, headers=self.reviewer).status_code, 422)

    @patch("app.operations.urllib.request.build_opener")
    def test_readiness_offline_provider_and_cache(self, opener):
        with patch.dict(os.environ, MODEL_MODE="rules"):
            self.assertEqual(self.client.get("/readyz").json()["provider_status"], "not_required")
        with patch.dict(os.environ, MODEL_MODE="local", MODEL_BASE_URL="https://example.com"):
            self.assertEqual(operations.Operations().provider_status(), "unavailable")
        opener.assert_not_called()
        with patch.dict(os.environ, MODEL_MODE="local", MODEL_ID="sample",
                        MODEL_BASE_URL="http://127.0.0.1:11434"):
            response = opener.return_value.open.return_value.__enter__.return_value
            response.read.return_value = b'{"models":[{"name":"sample:latest"}]}'
            for _ in range(2):
                self.assertEqual(self.client.get("/readyz").json()["provider_status"], "available")
            opener.return_value.open.assert_called_once_with("http://127.0.0.1:11434/api/tags", timeout=.5)
            response.read.return_value = b'{"models":[]}'
            self.assertEqual(operations.Operations().provider_status(), "missing_model")
            opener.return_value.open.side_effect = TimeoutError
            self.assertEqual(operations.Operations().provider_status(), "unavailable")
        with patch("app.store.connection", side_effect=sqlite3.OperationalError("hidden database location")):
            unavailable = self.client.get("/readyz")
            self.assertEqual(unavailable.status_code, 503)
            self.assertNotIn("hidden", unavailable.text)
