"""Static route and structure checks; these do not replace real browser smoke."""
import re
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from app.main import create_app


class StaticUIContractTests(unittest.TestCase):
    def test_dashboard_delivered(self):
        with tempfile.TemporaryDirectory() as temp:
            c = TestClient(create_app(db_path=Path(temp) / "ui.sqlite"))
            html = c.get("/")
            self.assertEqual(html.status_code, 200)
            self.assertIn("text/html", html.headers["content-type"])
            self.assertIn("Independent portfolio prototype", html.text)
            for element_id in ("page-overview", "page-run", "page-findings",
                               "page-review", "page-audit", "login-dialog", "ack-dialog",
                               "analysis-form", "result-summary", "finding-body", "review-list"):
                self.assertIn(f'id="{element_id}"', html.text)
            self.assertEqual(len(re.findall(r'id="([^"]+)"', html.text)),
                             len(set(re.findall(r'id="([^"]+)"', html.text))))
            js = c.get("/static/app.js")
            self.assertEqual(js.status_code, 200)
            self.assertIn("javascript", js.headers["content-type"])
            for route in ("/v1/auth/login", "/v1/snapshots", "/v1/runs",
                          "/v1/proposals", "/v1/audit", "/v1/findings/"):
                self.assertIn(route, js.text)
            self.assertNotRegex(html.text, r'<(?:script|link|img)[^>]+(?:src|href)="https?://')
            self.assertIn("escapeHTML", js.text)
            self.assertEqual(c.get("/healthz").status_code, 200)


if __name__ == "__main__":
    unittest.main()
