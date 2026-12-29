"""SQLite persistence with immutable source data, versioned sandbox and transactional audit."""

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import sqlite3

IDS = {
    "accounts": "account_id", "opportunities": "opp_id", "orders": "order_id",
    "invoices": "invoice_id", "receipts": "receipt_id", "courses": "course_id",
    "publishers": "publisher_id",
}

def now():
    return datetime.now(timezone.utc).isoformat()

def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)

def decode(value):
    return json.loads(value)

def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()

def new_id():
    return secrets.token_hex(16)

def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    result = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 180000)
    return salt + ":" + result.hex()

def password_matches(password, saved):
    salt = saved.split(":")[0]
    return secrets.compare_digest(password_hash(password, salt), saved)

def connection(path):
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=10000")
    return conn

@contextmanager
def transaction(path, write=False):
    conn = connection(path)
    try:
        conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()

def init_db(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = connection(path)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY, password_hash TEXT NOT NULL, role TEXT NOT NULL,
            active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY, username TEXT NOT NULL REFERENCES users(username),
            expires_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS snapshots (
            id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES users(username), hash TEXT NOT NULL,
            source_json TEXT NOT NULL, clean_json TEXT NOT NULL, issues_json TEXT NOT NULL,
            created_at TEXT NOT NULL, source TEXT NOT NULL, as_of_date TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS sandbox (
            snapshot_id TEXT NOT NULL REFERENCES snapshots(id), table_name TEXT NOT NULL,
            row_id TEXT NOT NULL, row_json TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1,
            PRIMARY KEY(snapshot_id, table_name, row_id)
        );
        CREATE TABLE IF NOT EXISTS runs (
            id TEXT PRIMARY KEY, snapshot_id TEXT NOT NULL REFERENCES snapshots(id),
            owner TEXT NOT NULL REFERENCES users(username), payload TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS proposals (
            id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES runs(id),
            snapshot_id TEXT NOT NULL REFERENCES snapshots(id), finding_id TEXT NOT NULL,
            table_name TEXT NOT NULL, row_id TEXT NOT NULL, field TEXT NOT NULL,
            before_json TEXT NOT NULL, after_json TEXT NOT NULL, expected_row_version INTEGER NOT NULL,
            proposal_version INTEGER NOT NULL DEFAULT 1, risk TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'proposed'
        );
        CREATE TABLE IF NOT EXISTS decisions (
            proposal_id TEXT NOT NULL REFERENCES proposals(id), proposal_version INTEGER NOT NULL,
            reviewer TEXT NOT NULL REFERENCES users(username), decision TEXT NOT NULL,
            reason TEXT NOT NULL, decided_at TEXT NOT NULL, PRIMARY KEY(proposal_id, proposal_version)
        );
        CREATE TABLE IF NOT EXISTS idempotency (
            actor TEXT NOT NULL REFERENCES users(username), operation TEXT NOT NULL, key TEXT NOT NULL,
            request_hash TEXT NOT NULL, response_json TEXT NOT NULL,
            PRIMARY KEY(actor, operation, key)
        );
        CREATE TABLE IF NOT EXISTS audit_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, actor TEXT NOT NULL REFERENCES users(username),
            action TEXT NOT NULL, object_id TEXT NOT NULL, metadata_json TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS proposals_by_run ON proposals(run_id,status);
        CREATE INDEX IF NOT EXISTS runs_by_owner ON runs(owner,created_at);
        CREATE INDEX IF NOT EXISTS audit_by_object ON audit_events(object_id);
        """)
        for username in ("analyst", "reviewer", "admin"):
            passwd = os.getenv(f"DEMO_{username.upper()}_PASSWORD", f"{username}-demo")
            if not conn.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
                conn.execute("INSERT INTO users(username,password_hash,role) VALUES(?,?,?)",
                             (username, password_hash(passwd), username))
        conn.commit()
    finally:
        conn.close()

def audit(conn, actor, action, object_id, metadata=None):
    conn.execute("INSERT INTO audit_events(ts,actor,action,object_id,metadata_json) VALUES(?,?,?,?,?)",
                 (now(), actor, action, object_id, encode(metadata or {})))

def snapshot_record(row):
    issues = decode(row["issues_json"])
    return {
        "id":row["id"], "owner":row["owner"], "hash":row["hash"], "created_at":row["created_at"],
        "source":row["source"], "as_of_date":row["as_of_date"], "validation_status":"validated",
        "row_counts":{k:len(v) for k,v in decode(row["clean_json"]).items() if isinstance(v,list)},
        "source_row_counts":{k:len(v) for k,v in decode(row["source_json"]).items() if isinstance(v,list)},
        "issues":issues,
    }

def store_snapshot(conn, owner, source, raw, clean, issues, as_of_date):
    sid = new_id()
    conn.execute("INSERT INTO snapshots VALUES(?,?,?,?,?,?,?,?,?)",
                 (sid, owner,digest(raw), encode(raw), encode(clean),encode(issues),now(),source,as_of_date))
    for table, rows in clean.items():
        if table not in IDS:
            continue
        for row in rows:
            conn.execute("INSERT INTO sandbox(snapshot_id,table_name,row_id,row_json,version) VALUES(?,?,?,?,1)",
                         (sid,table,str(row[IDS[table]]),encode(row)))
    audit(conn,owner,"snapshot_created",sid,{"source":source,"hash":digest(raw),"validation_issues":len(issues)})
    return snapshot_record(conn.execute("SELECT * FROM snapshots WHERE id=?",(sid,)).fetchone())

def sandbox_data(conn, snapshot):
    data = decode(snapshot["clean_json"])
    for table in IDS:
        if table in data:
            data[table] = []
    versions = {}
    for row in conn.execute("SELECT * FROM sandbox WHERE snapshot_id=? ORDER BY table_name,row_id",(snapshot["id"],)):
        data[row["table_name"]].append(decode(row["row_json"]))
        versions[(row["table_name"],row["row_id"])] = row["version"]
    return data, versions

def proposal_record(row):
    return {
        "id":row["id"], "run_id":row["run_id"], "snapshot_id":row["snapshot_id"], "finding_id":row["finding_id"],
        "table":row["table_name"], "row_id":row["row_id"], "field":row["field"],
        "before":decode(row["before_json"]), "after":decode(row["after_json"]),
        "expected_row_version":row["expected_row_version"],"proposal_version":row["proposal_version"],
        "risk":row["risk"], "status":row["status"],
    }
