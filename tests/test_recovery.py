"""Rehearse the operator reset using a disposable project and database only."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from app.main import create_app
from scripts import reset_demo


class RecoveryTest(unittest.TestCase):
    def test_confirm_reset_reseed_and_revoke_sessions(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            root = Path(tmp)
            db = root / "runtime" / "sesameflow.sqlite"
            other = root / "runtime" / "unrelated.sqlite"

            def login(client):
                token = client.post("/v1/auth/login", json={
                    "username": "analyst", "password": "analyst-demo"
                }).raise_for_status().json()["access_token"]
                return {"Authorization": "Bearer " + token}

            with TestClient(create_app(db)) as client:
                headers = login(client)
                original = client.post("/v1/snapshots", headers=headers, json={"seed":42}).json()
            other.write_text("untouched")
            with patch.object(reset_demo, "__file__", str(root / "scripts/reset_demo.py")), \
                    patch("sys.stdin.isatty", return_value=True), \
                    patch("builtins.input", side_effect=["no", "RESET"]):
                reset_demo.main()
                self.assertTrue(db.is_file())
                reset_demo.main()
            self.assertFalse(db.exists())
            self.assertEqual(other.read_text(), "untouched")
            with TestClient(create_app(db)) as restored:
                self.assertEqual(restored.get("/readyz").status_code, 200)
                self.assertEqual(restored.get("/v1/snapshots", headers=headers).status_code, 401)
                fresh = login(restored)
                self.assertEqual(restored.get("/v1/snapshots", headers=fresh).json(), [])
                new = restored.post("/v1/snapshots", headers=fresh, json={"seed":42}).json()
                self.assertNotEqual(new["id"], original["id"])
                self.assertEqual(new["hash"], original["hash"])
