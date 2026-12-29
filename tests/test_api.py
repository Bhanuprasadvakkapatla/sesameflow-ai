"""API integration, policy and transaction tests (real SQLite, no external services)."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

# The tests use actual deterministic domain data and no provider network.
os.environ.setdefault("MODEL_MODE", "rules")
from app.main import create_app, safe_csv
from app import store


class APITest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.temp.name) / "case.sqlite")
        self.app = create_app(self.path)
        self.client = TestClient(self.app)
        self.analyst = self.login("analyst")
        self.reviewer = self.login("reviewer")
        self.admin = self.login("admin")

    def tearDown(self):
        self.client.close()
        self.temp.cleanup()

    def login(self, role):
        r = self.client.post("/v1/auth/login",json={"username":role,"password":f"{role}-demo"})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()["role"],role)
        return {"Authorization":"Bearer "+r.json()["access_token"]}

    def seed(self, headers=None):
        r = self.client.post("/v1/snapshots",json={"seed":42},headers=headers or self.analyst)
        self.assertEqual(r.status_code,200,r.text)
        return r.json()

    def run_workflow(self,sid,workflow="sales",key="run-one",headers=None):
        r=self.client.post("/v1/runs",json={"snapshot_id":sid,"workflow":workflow,
                                          "request":f"Review {workflow} data","dry_run":True},
                           headers={**(headers or self.analyst),"Idempotency-Key":key})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()["status"],"completed",r.text)
        return r.json()

    def decide(self,p,headers=None,decision="approve"):
        return self.client.post(f"/v1/proposals/{p['id']}/decision",
                                json={"proposal_version":p["proposal_version"],"decision":decision,"reason":"Verified source evidence"},
                                headers=headers or self.reviewer)

    def apply(self,p,key="apply-one",headers=None):
        return self.client.post(f"/v1/proposals/{p['id']}/apply",
                                json={"proposal_version":p["proposal_version"]},
                                headers={**(headers or self.reviewer),"Idempotency-Key":key})

    def choose_sales(self,sid):
        run=self.run_workflow(sid)
        proposals=run["proposals"]
        self.assertTrue(proposals,"Generator must yield sales probability patch")
        return run,proposals[0]

    def test_auth_and_ownership(self):
        self.assertEqual(self.client.get("/v1/snapshots").status_code,401)
        self.assertEqual(self.client.post("/v1/auth/login",json={"username":"analyst","password":"incorrect"}).status_code,401)
        own=self.seed(self.admin)
        self.assertEqual(self.client.get(f"/v1/snapshots/{own['id']}",headers=self.analyst).status_code,404)
        self.assertEqual(self.client.get(f"/v1/snapshots/{own['id']}",headers=self.reviewer).status_code,200)
        self.assertEqual(self.client.get("/v1/audit",headers=self.analyst).status_code,403)

    def test_seed_provenance_and_all_workflows(self):
        s=self.seed()
        t=self.seed()
        self.assertEqual(s["hash"],t["hash"])
        for workflow in ["sales","finance","catalog"]:
            r=self.run_workflow(s["id"],workflow,key=f"run-{workflow}")
            self.assertTrue(r["metrics"])
            self.assertTrue(r["findings"])
            self.assertTrue(all(f["evidence"] for f in r["findings"]))
            self.assertEqual(r["snapshot_id"],s["id"])
            self.assertTrue(r["summary"])
            if workflow=="finance":
                self.assertEqual(r["proposals"],[])

    def test_run_idempotency_and_ambiguity(self):
        sid=self.seed()["id"]
        r=self.run_workflow(sid)
        retry=self.run_workflow(sid)
        self.assertEqual(r["id"],retry["id"])
        conflict=self.client.post("/v1/runs",json={"snapshot_id":sid,"workflow":"finance","request":"Finance review"},
                                  headers={**self.analyst,"Idempotency-Key":"run-one"})
        self.assertEqual(conflict.status_code,409)
        ambiguous=self.client.post("/v1/runs",json={"snapshot_id":sid,"request":"What is this?"},
                                   headers={**self.analyst,"Idempotency-Key":"clarify"})
        self.assertEqual(ambiguous.status_code,200,ambiguous.text)
        self.assertEqual(ambiguous.json()["status"],"needs_clarification")
        self.assertFalse(ambiguous.json()["findings"])

    def test_review_apply_idempotency_and_immutable_source(self):
        s=self.seed()
        r,p=self.choose_sales(s["id"])
        self.assertEqual(self.decide(p,self.analyst).status_code,403)
        self.assertEqual(self.apply(p).status_code,409)
        self.assertEqual(self.decide(p).status_code,200)
        self.assertEqual(self.decide(p).status_code,409)
        first=self.apply(p)
        self.assertEqual(first.status_code,200,first.text)
        self.assertEqual(first.json()["status"],"applied")
        self.assertEqual(self.apply(p).json(),first.json())
        self.assertEqual(self.apply(p,"different").status_code,409)
        with store.transaction(self.path) as conn:
            snap=conn.execute("SELECT * FROM snapshots WHERE id=?",(s["id"],)).fetchone()
            row=conn.execute("SELECT * FROM sandbox WHERE snapshot_id=? AND table_name=? AND row_id=?",(s["id"],p["table"],p["row_id"])).fetchone()
            original=next(x for x in store.decode(snap["clean_json"])[p["table"]] if x[store.IDS[p["table"]]]==p["row_id"])
            self.assertEqual(original[p["field"]],p["before"])
            self.assertEqual(store.decode(row["row_json"])[p["field"]],p["after"])
            self.assertEqual(row["version"],2)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM audit_events WHERE action='proposal_applied'").fetchone()[0],1)
        branch=self.client.post(f"/v1/snapshots/{s['id']}/branch",headers=self.analyst)
        self.assertEqual(branch.status_code,200,branch.text)
        self.assertNotEqual(branch.json()["hash"],s["hash"])
        actual=self.client.get(f"/v1/runs/{r['id']}",headers=self.analyst).json()
        self.assertEqual(next(x for x in actual["proposals"] if x["id"]==p["id"])["status"],"applied")

    def test_catalog_patch_is_canonical_and_applies(self):
        sid=self.seed()["id"]
        r=self.run_workflow(sid,workflow="catalog")
        self.assertTrue(r["tag_suggestions"])
        self.assertTrue(r["proposals"],"Seed must produce catalog review patches")
        p=r["proposals"][0]
        self.assertEqual(p["table"],"courses")
        self.assertEqual(p["field"],"tags")
        self.assertEqual(self.decide(p).status_code,200)
        result=self.apply(p)
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(result.json()["status"],"applied")

    def test_stale_concurrent_proposal(self):
        sid=self.seed()["id"]
        _,p=self.choose_sales(sid)
        second=self.run_workflow(sid,key="second-run")
        q=next(x for x in second["proposals"] if x["row_id"]==p["row_id"] and x["field"]==p["field"])
        self.assertEqual(self.decide(p).status_code,200)
        self.assertEqual(self.decide(q).status_code,200)
        self.assertEqual(self.apply(p).status_code,200)
        self.assertEqual(self.apply(q,key="stale").status_code,409)
        with store.transaction(self.path) as conn:
            self.assertEqual(conn.execute("SELECT status FROM proposals WHERE id=?",(q["id"],)).fetchone()[0],"stale")

    def test_apply_rollback_when_audit_fails(self):
        sid=self.seed()["id"]
        _,p=self.choose_sales(sid)
        self.assertEqual(self.decide(p).status_code,200)
        with patch("app.store.audit",side_effect=RuntimeError("simulated audit fault")):
            with TestClient(self.app,raise_server_exceptions=False) as client:
                response=client.post(f"/v1/proposals/{p['id']}/apply",json={"proposal_version":1},
                                     headers={**self.reviewer,"Idempotency-Key":"audit-failure"})
                self.assertEqual(response.status_code,500)
        with store.transaction(self.path) as conn:
            self.assertEqual(conn.execute("SELECT status FROM proposals WHERE id=?",(p["id"],)).fetchone()[0],"approved")
            row=conn.execute("SELECT * FROM sandbox WHERE snapshot_id=? AND table_name=? AND row_id=?",(sid,p["table"],p["row_id"])).fetchone()
            self.assertEqual(row["version"],1)
            self.assertEqual(store.decode(row["row_json"])[p["field"]],p["before"])
        self.assertEqual(self.apply(p,key="audit-failure").status_code,200)

    def test_policy_rejects_disallowed_patch_even_after_approval(self):
        sid=self.seed()["id"]
        _,p=self.choose_sales(sid)
        self.assertEqual(self.decide(p).status_code,200)
        with store.transaction(self.path,write=True) as conn:
            row=conn.execute("SELECT row_json FROM sandbox WHERE snapshot_id=? AND table_name=? AND row_id=?",(sid,p["table"],p["row_id"])).fetchone()
            amount=store.decode(row["row_json"])["amount_cents"]
            conn.execute("UPDATE proposals SET field='amount_cents',before_json=?,after_json=? WHERE id=?",(store.encode(amount),store.encode(amount+100),p["id"]))
        self.assertEqual(self.apply(p).status_code,403)

    def test_public_readonly_and_exports(self):
        read_only=TestClient(create_app(self.path,readonly=True))
        self.assertEqual(read_only.post("/v1/snapshots",json={"seed":42},headers=self.analyst).status_code,403)
        invalid=read_only.post("/v1/snapshots/upload",files={"files":("accounts.csv",b"account_id\nA-1")},headers=self.analyst)
        self.assertEqual(invalid.status_code,403)
        self.assertEqual(read_only.get("/healthz").json(),{"status":"ok"})
        read_only.close()
        r=self.run_workflow(self.seed()["id"])
        report=self.client.get(f"/v1/runs/{r['id']}/export?format=csv",headers=self.analyst)
        self.assertEqual(report.status_code,200)
        self.assertIn("source_hash",report.text)
        self.assertEqual(safe_csv("=SUM(1,2)"),"'=SUM(1,2)")
        self.assertEqual(safe_csv("  @danger"),"'  @danger")

    def test_upload_rejects_paths_and_malformed_csv(self):
        for filename,blob in [("../accounts.csv",b"account_id\nA-1"),("accounts.csv",b"account_id,name\nA-1"),
                              ("accounts.csv",b"foo,bar\na,b"),("accounts.csv",b"account_id,account_id\na,b")]:
            r=self.client.post("/v1/snapshots/upload",files={"files":(filename,blob)},headers=self.analyst)
            self.assertEqual(r.status_code,422,r.text)

    def test_simultaneous_decisions_and_apply(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        sid = self.seed()["id"]
        run, p = self.choose_sales(sid)
        def twice(action):
            barrier = Barrier(2)
            def worker(i):
                barrier.wait(timeout=5)
                return action(i).status_code
            with ThreadPoolExecutor(2) as pool:
                return sorted(pool.map(worker, [0, 1]))
        self.assertEqual(twice(lambda _: self.decide(p)), [200, 409])
        self.assertEqual(twice(lambda i: self.apply(p, key=f"parallel-{i}")), [200, 409])
        events = self.client.get("/v1/audit",params={"run_id":run["id"]},headers=self.reviewer).json()
        self.assertEqual(sum(e["action"]=="proposal_applied" for e in events), 1)
        self.assertEqual(sum(e["action"]=="proposal_approved" for e in events), 1)

    def test_acknowledge_old_finance_advisory(self):
        run = self.run_workflow(self.seed()["id"],"finance")
        with store.transaction(self.path,write=True) as conn:
            conn.executemany("INSERT INTO runs VALUES(?,?,?,?,?)",
                [(store.new_id(),run["snapshot_id"],"analyst",'{"findings":[]}',store.now()) for _ in range(1001)])
        url = f"/v1/findings/{run['findings'][0]['id']}/acknowledge"
        body = {"reason":"Manual review complete"}
        self.assertEqual(self.client.post(url,headers=self.analyst,json=body).status_code,403)
        self.assertEqual(self.client.post(url,headers=self.reviewer,json=body).status_code,200)
        self.assertEqual(self.client.get("/v1/audit",params={"run_id":run["id"]},
            headers=self.reviewer).json()[0]["action"], "finding_acknowledged")

    def test_csv_roundtrip_and_bad_tags(self):
        files = [("files",(path.name,path.read_bytes())) for path in sorted(Path("data/seed").glob("*.csv"))]
        snapshot = self.client.post("/v1/snapshots/upload",files=files,headers=self.analyst)
        self.assertEqual(snapshot.status_code,200)
        self.assertEqual(snapshot.json()["hash"], self.seed()["hash"])
        for malformed in (b'NaN', b'[1e999]', b'['*1200+b']'*1200):
            data = b'course_id,tags\nC-123,'+malformed+b'\n'
            bad = self.client.post("/v1/snapshots/upload",files={"files":("courses.csv",data)},headers=self.analyst)
            self.assertEqual(bad.status_code,200)
            self.assertEqual(len(bad.json()["issues"]),1)
        with patch("app.main.MAX_UPLOAD_BYTES",5):
            response = self.client.post("/v1/snapshots/upload",files={"files":("accounts.csv", b"account_id\n")},headers=self.analyst)
            self.assertEqual(response.status_code,413)

if __name__=="__main__": unittest.main()
