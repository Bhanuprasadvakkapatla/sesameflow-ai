"""FastAPI service for an independent, synthetic-data-only local demo."""
from collections import Counter, defaultdict, deque
import csv
from datetime import date, datetime, timedelta, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import time
from threading import BoundedSemaphore, Lock
from typing import Any, Literal, NoReturn

from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from app import ai, domain, operations, store

AS_OF = "2026-12-15"
DISCLAIMER = "Independent portfolio prototype. Not affiliated with or endorsed by OpenSesame. All records are synthetic; sandbox only."
MAX_ROWS = 10000
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES","10485760"))
GRAPH_VERSION = "1.0"
STAGE_BPS = {"prospecting":1000,"qualification":2500,"proposal":5000,
             "negotiation":7500,"closed_won":10000,"closed_lost":0}

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")
class Login(Strict):
    username: str = Field(min_length=1,max_length=64)
    password: str = Field(min_length=1,max_length=128)
class SnapshotRequest(Strict):
    seed: int = Field(default=42, ge=0,le=999999)
    as_of_date: date = date.fromisoformat(AS_OF)
class RunRequest(Strict):
    snapshot_id: str = Field(min_length=1,max_length=80)
    workflow: Literal["sales","finance","catalog"] | None = None
    request: str = Field(min_length=1,max_length=1000)
    as_of_date: date = date.fromisoformat(AS_OF)
    dry_run: Literal[True] = True
class Decision(Strict):
    decision: Literal["approve","reject"]
    proposal_version: int = Field(ge=1)
    reason: str = Field(min_length=1,max_length=500)
class Apply(Strict):
    proposal_version: int = Field(default=1,ge=1)
class Acknowledge(Strict):
    reason: str = Field(min_length=1,max_length=500)

def error(code,message) -> NoReturn:
    raise HTTPException(code,message)

def safe_csv(value):
    text = value if isinstance(value,str) else store.encode(value)
    if text.lstrip().startswith(("=","+","-","@")) or text.startswith(("\t","\r","\n")):
        return "'" + text
    return text

def allowed_patch(patch, row):
    """Independently enforce field policy, types, and mock stage mapping."""
    if not isinstance(patch,dict) or not row:
        return False
    field = patch.get("field")
    after = patch.get("after")
    if row.get(field) != patch.get("before") or row.get(field) == after:
        return False
    if patch.get("table") == "opportunities" and field == "probability_bps":
        return type(after) is int and after == STAGE_BPS.get(row.get("stage"))
    if patch.get("table") == "courses" and field == "tags":
        return isinstance(after,list) and len(after) <= 15 and len(set(str(t) for t in after))==len(after) and all(isinstance(t,str) and 0<len(t)<=64 for t in after) and taxonomy_valid(row,after)
    return False

def taxonomy_valid(row, tags):
    """The same domain taxonomy defines allowed IDs; no arbitrary tags."""
    taxonomy = getattr(domain,"TAXONOMY",{})
    category = row.get("category")
    entry = taxonomy.get(category,{}) if isinstance(taxonomy,dict) else {}
    if isinstance(entry,dict):
        candidates = entry.get("tags",entry.get("approved_tags",entry.get("glossary",entry)))
    else:
        candidates = entry
    if isinstance(candidates, dict):
        candidates=list(candidates)
    # Support category definitions with a nested tag glossary.
    if isinstance(candidates,(list,tuple,set)):
        return set(tags).issubset(set(candidates))
    return False

def create_app(db_path=None, readonly=None):
    path = str(db_path or os.getenv("DATABASE_PATH","var/sesameflow.sqlite"))
    public = (os.getenv("DEMO_PUBLIC_READONLY","0").lower() in {"1","true","yes"}) if readonly is None else readonly
    app = FastAPI(title="SesameFlow AI",version="0.2.0",description=DISCLAIMER)
    app.state.db_path=path
    app.state.readonly=public
    # Idempotent initialization also supports eager TestClient usage.
    store.init_db(path)
    telemetry = operations.Operations()
    attempts: defaultdict[str, deque[float]] = defaultdict(deque)
    attempts_lock = Lock()
    run_slots = BoundedSemaphore(2)
    static = Path(__file__).parent / "static"
    if static.exists():
        app.mount("/static",StaticFiles(directory=static),name="static")

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        # Content-Length is an early bound; per-file actual-byte checks still enforce CSV limits.
        if request.url.path.endswith("/upload"):
            length=request.headers.get("content-length")
            if length and length.isdigit() and int(length)>7*MAX_UPLOAD_BYTES+65536:
                telemetry.observe(request, 413)
                return JSONResponse({"detail":"Upload body exceeds limit"},status_code=413)
        try:
            response=await call_next(request)
        except Exception:
            telemetry.observe(request, 500)
            raise
        telemetry.observe(request, response.status_code)
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["Referrer-Policy"]="no-referrer"
        response.headers["X-Frame-Options"]="DENY"
        if request.url.path.startswith("/v1/"):
            response.headers["Cache-Control"]="no-store"
        return response

    def run_slot():
        if not run_slots.acquire(blocking=False):
            error(429,"Two analyses already running; try again shortly")
        try:
            yield
        finally:
            run_slots.release()

    def auth(authorization: str | None = Header(default=None)):
        if not authorization or not authorization.startswith("Bearer "):
            error(401,"Authentication required")
        token = authorization[7:]
        if len(token)>128:
            error(401,"Authentication required")
        digest = hashlib.sha256(token.encode()).hexdigest()
        with store.transaction(path) as conn:
            user = conn.execute("SELECT u.username,u.role FROM users u JOIN sessions s ON s.username=u.username WHERE s.token_hash=? AND s.expires_at>? AND u.active=1",(digest,store.now())).fetchone()
        if not user:
            error(401,"Authentication required")
        return dict(user)

    def roles(user,*allowed):
        if user["role"] not in allowed:
            error(403,"Role not permitted")
    def writable():
        if public:
            error(403,"Public read-only mode: writes and uploads are disabled")
    def owns(user,row):
        return row is not None and (user["role"] in ("reviewer","admin") or row["owner"]==user["username"])
    def load_snapshot(conn,sid,user):
        row=conn.execute("SELECT * FROM snapshots WHERE id=?",(sid,)).fetchone()
        if not owns(user,row):
            error(404,"Snapshot not found")
        return row
    def load_run(conn,rid,user):
        row=conn.execute("SELECT * FROM runs WHERE id=?",(rid,)).fetchone()
        if not owns(user,row):
            error(404,"Run not found")
        return row
    def load_proposal(conn,pid,user):
        row=conn.execute("SELECT * FROM proposals WHERE id=?",(pid,)).fetchone()
        if not row:
            error(404,"Proposal not found")
        load_run(conn,row["run_id"],user)
        return row
    def run_record(conn,row):
        result=store.decode(row["payload"])
        result["proposals"]=[store.proposal_record(p) for p in conn.execute("SELECT * FROM proposals WHERE run_id=? ORDER BY row_id,id",(row["id"],))]
        return result
    def key_checked(key):
        if not key or not 1<=len(key)<=128 or re.search(r"[\r\n]",key):
            error(422,"Idempotency-Key header required (1–128 characters)")
        return key
    def replay(conn,user,op,key,request_hash):
        old=conn.execute("SELECT request_hash,response_json FROM idempotency WHERE actor=? AND operation=? AND key=?",(user["username"],op,key)).fetchone()
        if old:
            if old["request_hash"] != request_hash:
                error(409,"Idempotency key already used with different payload")
            return store.decode(old["response_json"])
        return None
    def save_replay(conn,user,op,key,request_hash,result):
        conn.execute("INSERT INTO idempotency VALUES(?,?,?,?,?)",(user["username"],op,key,request_hash,store.encode(result)))

    @app.get("/",include_in_schema=False)
    def index():
        if (static/"index.html").exists():
            return FileResponse(static/"index.html")
        return {"name":"SesameFlow AI","docs":"/docs","disclaimer":DISCLAIMER}

    @app.get("/healthz")
    def health():
        return {"status":"ok"}

    @app.get("/readyz")
    def ready():
        try:
            with store.transaction(path) as conn:
                conn.execute("SELECT 1 FROM runs LIMIT 1")
        except sqlite3.Error:
            return JSONResponse({"status":"unavailable","storage":"unavailable"},status_code=503)
        return {"status":"ready","storage":"ok","mode":operations.model_mode(),
                "provider_status":telemetry.provider_status(),"public_readonly":public}

    @app.get("/v1/metrics")
    def metrics(user=Depends(auth)):
        roles(user,"reviewer","admin")
        with store.transaction(path) as conn:
            return telemetry.report(conn)

    @app.post("/v1/auth/login")
    def login(body: Login):
        with attempts_lock:
            # Keep only bounded buckets for the three seeded accounts plus unknown names.
            bucket=attempts[body.username if body.username in ("analyst","reviewer","admin") else "other"]
            t=time.monotonic()
            while bucket and t-bucket[0]>60:
                bucket.popleft()
            if len(bucket)>=10:
                error(429,"Too many login attempts")
            bucket.append(t)
        with store.transaction(path,write=True) as conn:
            user=conn.execute("SELECT * FROM users WHERE username=? AND active=1",(body.username,)).fetchone()
            if not user or not store.password_matches(body.password,user["password_hash"]):
                error(401,"Incorrect username or password")
            token=secrets.token_urlsafe(32)
            expiry=(datetime.now(timezone.utc)+timedelta(hours=4)).isoformat()
            conn.execute("DELETE FROM sessions WHERE expires_at<=?",(store.now(),))
            conn.execute("INSERT INTO sessions VALUES(?,?,?)",(hashlib.sha256(token.encode()).hexdigest(),body.username,expiry))
            store.audit(conn,body.username,"login",body.username)
        with attempts_lock:
            bucket.clear()
        return {"access_token":token,"token_type":"bearer","username":body.username,"role":user["role"],"expires_at":expiry,"public_readonly":public}

    @app.get("/v1/snapshots")
    def snapshots(user=Depends(auth)):
        with store.transaction(path) as conn:
            rows=conn.execute("SELECT * FROM snapshots ORDER BY created_at DESC")
            return [store.snapshot_record(r) for r in rows if owns(user,r)]

    @app.post("/v1/snapshots")
    def create_snapshot(body: SnapshotRequest,user=Depends(auth)):
        writable(); roles(user,"analyst","admin")
        raw=domain.generate(seed=body.seed,scale=1)
        clean,issues=domain.validate(raw)
        with store.transaction(path,write=True) as conn:
            return store.store_snapshot(conn,user["username"],f"seed:{body.seed}:v1",raw,clean,issues,str(body.as_of_date))

    @app.post("/v1/snapshots/upload")
    async def upload(files: list[UploadFile]=File(...),user=Depends(auth)):
        writable(); roles(user,"analyst","admin")
        if not 1<=len(files)<=7:
            error(422,"Upload between 1 and 7 named synthetic CSV files")
        raw={}
        int_fields={"amount_cents","probability_bps","duration_minutes"}
        for file in files:
            filename=file.filename or ""
            if filename not in {f"{name}.csv" for name in store.IDS}:
                error(422,"Invalid filename; use documented table.csv names")
            table=filename[:-4]
            if table in raw:
                error(422,"Duplicate filename")
            blob=await file.read(MAX_UPLOAD_BYTES+1)
            if len(blob)>MAX_UPLOAD_BYTES:
                error(413,"CSV exceeds size limit")
            try:
                reader=csv.DictReader(io.StringIO(blob.decode("utf-8-sig")),strict=True)
                if not reader.fieldnames or len(set(reader.fieldnames))!=len(reader.fieldnames) or len(reader.fieldnames)>32:
                    error(422,"Missing, duplicate or excessive CSV header fields")
                if store.IDS[table] not in reader.fieldnames:
                    error(422,"CSV missing primary key column")
                rows: list[dict[str, Any]] = []
                for row in reader:
                    if None in row or any(v is None for v in row.values()):
                        error(422,"Malformed CSV row")
                    if len(rows)>=MAX_ROWS:
                        error(413,"CSV row limit exceeded")
                    if any(len(v)>4000 for v in row.values()):
                        error(422,"CSV text field exceeds limit")
                    for field,value in row.items():
                        if field in int_fields:
                            try:
                                row[field]=int(value)
                            except ValueError:
                                pass
                        elif field=="tags":
                            try:
                                tags = json.loads(value)
                                # Preserve malformed cells verbatim for quarantine. Never
                                # persist non-finite numbers or lone Unicode surrogates.
                                if isinstance(tags, list) and all(isinstance(tag, str) for tag in tags):
                                    store.encode(tags).encode("utf-8")
                                    row[field] = tags
                            except (ValueError, RecursionError):
                                pass
                        elif field=="active" and value.lower() in ("true","false"):
                            row[field]=value.lower()=="true"
                    rows.append(row)
                raw[table]=rows
            except (UnicodeError,csv.Error) as exc:
                error(422,f"Invalid CSV: {type(exc).__name__}")
        for key in store.IDS:
            raw.setdefault(key,[])
        clean,issues=domain.validate(raw)
        with store.transaction(path,write=True) as conn:
            return store.store_snapshot(conn,user["username"],"csv-upload",raw,clean,issues,AS_OF)

    @app.get("/v1/snapshots/{sid}")
    def snapshot(sid,user=Depends(auth)):
        with store.transaction(path) as conn:
            return store.snapshot_record(load_snapshot(conn,sid,user))

    @app.get("/v1/snapshots/{sid}/sandbox")
    def sandbox(sid,user=Depends(auth)):
        with store.transaction(path) as conn:
            snap=load_snapshot(conn,sid,user)
            data,versions=store.sandbox_data(conn,snap)
            return {"snapshot_id":sid,"data":data,"versions":[{"table":t,"row_id":r,"version":v} for (t,r),v in versions.items()]}

    @app.post("/v1/snapshots/{sid}/branch")
    def branch(sid,user=Depends(auth)):
        writable(); roles(user,"analyst","admin")
        with store.transaction(path,write=True) as conn:
            snap=load_snapshot(conn,sid,user)
            raw,_=store.sandbox_data(conn,snap)
            clean,issues=domain.validate(raw)
            return store.store_snapshot(conn,user["username"],f"sandbox:{sid}",raw,clean,issues,snap["as_of_date"])

    @app.get("/v1/runs")
    def runs(user=Depends(auth)):
        with store.transaction(path) as conn:
            return [run_record(conn,row) for row in conn.execute("SELECT * FROM runs ORDER BY created_at DESC LIMIT 100") if owns(user,row)]

    @app.post("/v1/runs",dependencies=[Depends(run_slot)])
    def run(body: RunRequest,request: Request,user=Depends(auth),idempotency_key: str|None=Header(default=None)):
        writable(); roles(user,"analyst","admin")
        key=key_checked(idempotency_key)
        req_hash=store.digest(body.model_dump(mode="json"))
        start=time.perf_counter()
        with store.transaction(path) as conn:
            old=replay(conn,user,"run",key,req_hash)
            if old is not None:
                request.state.run_id=old["id"]
                return old
            snap=load_snapshot(conn,body.snapshot_id,user)
            data=store.decode(snap["clean_json"])
            issues=store.decode(snap["issues_json"])
            raw=store.decode(snap["source_json"])
        routing=ai.plan(body.request,body.workflow)
        workflow=routing.get("workflow")
        intent=routing.get("intent")
        rid=store.new_id()
        request.state.run_id=rid
        result={"id":rid,"snapshot_id":body.snapshot_id,"workflow":workflow,"mode":routing.get("mode","rules"),
                "plan":routing,"as_of_date":str(body.as_of_date),"graph_version":GRAPH_VERSION,
                "status":"needs_clarification","metrics":{},"findings":[],"proposals":[],
                "summary":routing.get("rationale","Choose a supported workflow."),"disclaimer":DISCLAIMER}
        if intent=="analyze" and workflow in ("sales","finance","catalog"):
            computed=domain.evaluate(workflow,data,str(body.as_of_date))
            findings=computed["findings"]
            # Structural issues remain visible independent from domain evaluation, scoped to workflow where possible.
            tables={"sales":{"accounts","opportunities","orders"},"finance":{"accounts","invoices","receipts"},"catalog":{"courses","publishers"}}[workflow]
            for issue in issues:
                if any(e.get("table") in tables for e in issue.get("evidence",[])):
                    findings.append(issue)
            # Check every cited field against immutable, validated input or raw quarantine record.
            # Domain messages are deterministic; untrusted model output never supplies evidence.
            evidence_index=defaultdict(list)
            for table,rows in raw.items():
                if table in store.IDS:
                    for row in rows:
                        evidence_index[(table,str(row.get(store.IDS[table],"")))].append(row)
            for table,rows in data.items():
                if table in store.IDS:
                    for row in rows:
                        evidence_index[(table,str(row.get(store.IDS[table],"")))].append(row)
            for finding in findings:
                finding["id"]=store.new_id()
                if not finding.get("evidence"):
                    error(500,"Generated finding lacks source evidence")
                for evidence in finding["evidence"]:
                    rows=evidence_index[(evidence.get("table"),str(evidence.get("row_id")))]
                    if not any(all(field in row and row[field]==value for field,value in evidence.get("fields",{}).items()) for row in rows):
                        error(500,"Generated evidence does not match the source snapshot")
                    evidence["snapshot_id"]=body.snapshot_id
            result.update({"status":"completed","metrics":computed["metrics"],"findings":findings, **{key:value for key,value in computed.items() if key not in ("metrics","findings")}})
            result["metrics"]["quarantined_findings"]=sum(1 for i in issues if any(e.get("table") in tables for e in i.get("evidence",[])))
            result["metrics"]["finding_count"]=len(findings)
            result["metrics"]["findings_by_rule"]=dict(Counter(f["rule"] for f in findings))
            result["evidence_verified"]=True
            result["aggregate_query_id"]=store.digest({"snapshot_hash":snap["hash"],"workflow":workflow,"as_of_date":str(body.as_of_date),"version":GRAPH_VERSION})
            explanation=ai.explain(computed,result["mode"])
            result.update({key: value for key,value in explanation.items() if key in ("summary","mode","fallback_reason","model_id","evidence_indices","explainer_stats")})
            # Keep non-LLM routing fallback distinct if explanation uses templates.
            result["planner_mode"]=routing.get("mode","rules")
        result["latency_ms"]=round((time.perf_counter()-start)*1000,2)
        result["created_at"]=store.now()
        with store.transaction(path,write=True) as conn:
            old=replay(conn,user,"run",key,req_hash)
            if old is not None:
                request.state.run_id=old["id"]
                return old
            load_snapshot(conn,body.snapshot_id,user)
            conn.execute("INSERT INTO runs VALUES(?,?,?,?,?)",(rid,body.snapshot_id,user["username"],store.encode(result),store.now()))
            if result["status"]=="completed":
                for finding in result["findings"]:
                    patch=finding.pop("patch",None)
                    if not patch or workflow=="finance":
                        continue
                    table,row_id=patch.get("table"),str(patch.get("row_id"))
                    source=next((r for r in data.get(table,[]) if str(r.get(store.IDS.get(table)))==row_id),None)
                    current=conn.execute("SELECT * FROM sandbox WHERE snapshot_id=? AND table_name=? AND row_id=?",(body.snapshot_id,table,row_id)).fetchone()
                    # A new run of an immutable source cannot refresh proposal versions blindly.
                    if not current or current["version"]!=1 or not allowed_patch(patch,source):
                        continue
                    pid=store.new_id()
                    conn.execute("INSERT INTO proposals(id,run_id,snapshot_id,finding_id,table_name,row_id,field,before_json,after_json,expected_row_version,risk) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                                 (pid,rid,body.snapshot_id,finding["id"],table,row_id,patch["field"],store.encode(patch["before"]),store.encode(patch["after"]),1,"low" if table=="opportunities" else "medium"))
                conn.execute("UPDATE runs SET payload=? WHERE id=?",(store.encode(result),rid))
            store.audit(conn,user["username"],"run_completed" if result["status"]=="completed" else "run_clarification",rid,{"workflow":workflow,"mode":result["mode"],"snapshot_id":body.snapshot_id,"findings":len(result["findings"])})
            result=run_record(conn,conn.execute("SELECT * FROM runs WHERE id=?",(rid,)).fetchone())
            save_replay(conn,user,"run",key,req_hash,result)
            return result

    @app.get("/v1/runs/{rid}")
    def get_run(rid,user=Depends(auth)):
        with store.transaction(path) as conn:
            return run_record(conn,load_run(conn,rid,user))

    @app.get("/v1/proposals")
    def proposals(response: Response,run_id: str|None=None,status: str|None=None,user=Depends(auth),
                  limit: int=Query(1000,ge=1,le=1000),offset: int=Query(0,ge=0,le=2**31-1)):
        with store.transaction(path) as conn:
            if run_id:
                load_run(conn,run_id,user)
            sql="SELECT p.* FROM proposals p JOIN runs r ON r.id=p.run_id WHERE 1=1"
            args=[]
            if user["role"]=="analyst":
                sql+=" AND r.owner=?"; args.append(user["username"])
            if run_id:
                sql+=" AND p.run_id=?"; args.append(run_id)
            if status:
                sql+=" AND p.status=?"; args.append(status)
            response.headers["X-Total-Count"]=str(conn.execute("SELECT COUNT(*) FROM ("+sql+")",args).fetchone()[0])
            rows=conn.execute(sql+" ORDER BY p.row_id,p.id LIMIT ? OFFSET ?",[*args,limit,offset])
            return [store.proposal_record(row) for row in rows]

    @app.post("/v1/proposals/{pid}/decision")
    def decide(pid,body: Decision,request: Request,user=Depends(auth)):
        writable(); roles(user,"reviewer")
        if not body.reason.strip():
            error(422,"Reason must not be blank")
        with store.transaction(path,write=True) as conn:
            proposal=load_proposal(conn,pid,user)
            request.state.proposal_id=proposal["id"]
            request.state.run_id=proposal["run_id"]
            run=load_run(conn,proposal["run_id"],user)
            if run["owner"]==user["username"]:
                error(403,"Reviewer cannot approve own run")
            if proposal["proposal_version"]!=body.proposal_version or proposal["status"]!="proposed":
                error(409,"Proposal version/status changed")
            state="approved" if body.decision=="approve" else "rejected"
            conn.execute("INSERT INTO decisions VALUES(?,?,?,?,?,?)",(pid,body.proposal_version,user["username"],body.decision,body.reason.strip(),store.now()))
            conn.execute("UPDATE proposals SET status=? WHERE id=?",(state,pid))
            store.audit(conn,user["username"],f"proposal_{state}",pid,{"run_id":proposal["run_id"],"proposal_version":body.proposal_version,"reason":body.reason.strip()})
            return store.proposal_record(conn.execute("SELECT * FROM proposals WHERE id=?",(pid,)).fetchone())

    @app.post("/v1/proposals/{pid}/apply")
    def apply(pid,body: Apply,request: Request,user=Depends(auth),idempotency_key: str|None=Header(default=None)):
        writable(); roles(user,"reviewer")
        key=key_checked(idempotency_key)
        request_hash=store.digest({"id":pid,**body.model_dump()})
        stale=False
        with store.transaction(path,write=True) as conn:
            old=replay(conn,user,"apply",key,request_hash)
            if old is not None:
                request.state.proposal_id=old["id"]
                request.state.run_id=old["run_id"]
                return old
            proposal=load_proposal(conn,pid,user)
            request.state.proposal_id=proposal["id"]
            request.state.run_id=proposal["run_id"]
            if proposal["proposal_version"]!=body.proposal_version or proposal["status"]!="approved":
                error(409,"Only approved current proposals can be applied")
            decision=conn.execute("SELECT * FROM decisions WHERE proposal_id=? AND proposal_version=? AND decision='approve'",(pid,body.proposal_version)).fetchone()
            if decision is None or decision["reviewer"]!=user["username"]:
                error(403,"Approval by this reviewer required")
            p=store.proposal_record(proposal)
            current=conn.execute("SELECT * FROM sandbox WHERE snapshot_id=? AND table_name=? AND row_id=?",(p["snapshot_id"],p["table"],p["row_id"])).fetchone()
            row=store.decode(current["row_json"]) if current else None
            if not current or row is None or current["version"]!=p["expected_row_version"] or row.get(p["field"])!=p["before"]:
                conn.execute("UPDATE proposals SET status='stale' WHERE id=?",(pid,))
                store.audit(conn,user["username"],"proposal_stale",pid,{"run_id":p["run_id"]})
                stale=True
            else:
                if p["risk"] not in ("low","medium") or not allowed_patch(p,row):
                    error(403,"Patch policy disallows change")
                row[p["field"]]=p["after"]
                changed=conn.execute("UPDATE sandbox SET row_json=?,version=version+1 WHERE snapshot_id=? AND table_name=? AND row_id=? AND version=?",
                                     (store.encode(row),p["snapshot_id"],p["table"],p["row_id"],p["expected_row_version"])).rowcount
                if changed!=1:
                    error(409,"Version conflict")
                conn.execute("UPDATE proposals SET status='applied' WHERE id=?",(pid,))
                store.audit(conn,user["username"],"proposal_applied",pid,{"run_id":p["run_id"],"table":p["table"],"row_id":p["row_id"],"field":p["field"],"before":p["before"],"after":p["after"],"row_version":p["expected_row_version"]+1})
                output=store.proposal_record(conn.execute("SELECT * FROM proposals WHERE id=?",(pid,)).fetchone())
                output["row_version"]=p["expected_row_version"]+1
                save_replay(conn,user,"apply",key,request_hash,output)
        if stale:
            error(409,"Stale sandbox row; create a new snapshot and proposal")
        return output

    @app.post("/v1/findings/{fid}/acknowledge")
    def acknowledge(fid,body: Acknowledge,user=Depends(auth)):
        writable(); roles(user,"reviewer")
        if not body.reason.strip():
            error(422,"Reason must not be blank")
        with store.transaction(path,write=True) as conn:
            run = conn.execute("""
                SELECT runs.id FROM runs, json_each(runs.payload, '$.findings') AS finding
                WHERE json_extract(finding.value, '$.id') = ? LIMIT 1
            """, (fid,)).fetchone()
            if run:
                store.audit(conn,user["username"],"finding_acknowledged",fid,{"run_id":run["id"],"reason":body.reason.strip()})
                return {"id":fid,"status":"acknowledged"}
        error(404,"Finding not found")

    @app.get("/v1/audit")
    def audit_events(response: Response,run_id: str|None=None,user=Depends(auth),
                     limit: int=Query(1000,ge=1,le=1000),offset: int=Query(0,ge=0,le=2**31-1)):
        roles(user,"reviewer","admin")
        with store.transaction(path) as conn:
            events=[]
            where=" WHERE object_id=? OR json_extract(metadata_json,'$.run_id')=?" if run_id else ""
            args=[run_id,run_id] if run_id else []
            response.headers["X-Total-Count"]=str(conn.execute("SELECT COUNT(*) FROM audit_events"+where,args).fetchone()[0])
            sql="SELECT * FROM audit_events"+where+" ORDER BY id DESC LIMIT ? OFFSET ?"
            for row in conn.execute(sql,[*args,limit,offset]):
                meta=store.decode(row["metadata_json"])
                events.append({"id":row["id"],"ts":row["ts"],"actor":row["actor"],"action":row["action"],"object_id":row["object_id"],"metadata":meta})
            return events

    @app.get("/v1/runs/{rid}/export")
    def export(rid,format:Literal["csv","json"]="json",user=Depends(auth)):
        with store.transaction(path) as conn:
            row=load_run(conn,rid,user)
            data=run_record(conn,row)
            data["source_hash"]=load_snapshot(conn,row["snapshot_id"],user)["hash"]
        if format=="json":
            return JSONResponse(data,headers={"Content-Disposition":f'attachment; filename="{rid}.json"'})
        out=io.StringIO()
        fields=["disclaimer","run_id","snapshot_id","source_hash","mode","rule","severity","message","evidence","proposal_status"]
        writer=csv.DictWriter(out,fieldnames=fields)
        writer.writeheader()
        statuses={p["finding_id"]:p["status"] for p in data["proposals"]}
        for finding in data["findings"]:
            record={"disclaimer":DISCLAIMER,"run_id":rid,"snapshot_id":data["snapshot_id"],"source_hash":data["source_hash"],
                    "mode":data["mode"],"rule":finding["rule"],"severity":finding["severity"],"message":finding["message"],
                    "evidence":finding["evidence"],"proposal_status":statuses.get(finding["id"],"advisory")}
            writer.writerow({key:safe_csv(value) for key,value in record.items()})
        return Response(out.getvalue(),media_type="text/csv",headers={"Content-Disposition":f'attachment; filename="{rid}.csv"'})

    return app

app = create_app()
