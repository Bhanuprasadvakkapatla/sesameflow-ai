"""Time authenticated synchronous SesameFlow requests over loopback HTTP."""
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import secrets
import socket
import statistics
import tempfile
import threading
import time
from contextlib import contextmanager
from unittest.mock import patch

import httpx
import uvicorn

from app import domain, store

ROOT = Path(__file__).resolve().parents[1]
SEED, SCALE, REPEATS = 501, 13, 6
TABLES = {
    "sales": ["accounts", "opportunities", "orders"],
    "finance": ["accounts", "invoices", "receipts"],
    "catalog": ["courses", "publishers"],
}
PROMPTS = {
    "sales": "Audit the sales pipeline",
    "finance": "Reconcile invoices and receipts",
    "catalog": "Review course metadata and taxonomy tags",
}


def source_hashes():
    files = [*sorted((ROOT / "app").glob("*.py")), Path(__file__).resolve()]
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def csv_bytes(table, rows):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=domain.FIELDS[table], lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: store.encode(v) if isinstance(v, (list, bool)) else v
                         for k, v in row.items()})
    return output.getvalue().encode("utf-8")


@contextmanager
def isolated_server():
    """Use a new database, an OS-selected loopback port and short-lived credentials."""
    with tempfile.TemporaryDirectory() as directory, socket.socket() as sock:
        db = str(Path(directory) / "bench.sqlite")
        passwords = {f"DEMO_{role}_PASSWORD": secrets.token_urlsafe()
                     for role in ("ANALYST", "REVIEWER", "ADMIN")}
        with patch.dict(os.environ, DATABASE_PATH=db, MODEL_MODE="rules",
                        DEMO_PUBLIC_READONLY="0", **passwords):
            # Import only after setting DATABASE_PATH because the module creates an app.
            from app.main import create_app
            app = create_app(db)
            sock.bind(("127.0.0.1", 0))
            server = uvicorn.Server(uvicorn.Config(
                app, log_level="warning", access_log=False, proxy_headers=False))
            thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
            thread.start()
            try:
                deadline = time.monotonic() + 10
                while not server.started:
                    if not thread.is_alive() or time.monotonic() > deadline:
                        raise RuntimeError("Local benchmark server did not start")
                    time.sleep(.01)
                with httpx.Client(base_url=f"http://127.0.0.1:{sock.getsockname()[1]}",
                                  trust_env=False, timeout=60) as client:
                    session = client.post("/v1/auth/login", json={
                        "username": "analyst", "password": passwords["DEMO_ANALYST_PASSWORD"]
                    }).raise_for_status().json()
                    client.headers["Authorization"] = "Bearer " + session["access_token"]
                    yield client, db
            finally:
                server.should_exit = True
                thread.join(10)
                if thread.is_alive():
                    raise RuntimeError("Local benchmark server did not stop")


def post(client, path, **kwargs):
    start = time.perf_counter_ns()
    response = client.post(path, **kwargs).raise_for_status()
    result = response.json()
    return result, round((time.perf_counter_ns() - start) / 1e6, 3)


def benchmark(client, db):
    from app.main import MAX_ROWS, MAX_UPLOAD_BYTES
    raw = domain.generate(seed=SEED, scale=SCALE)
    raw["courses"] = raw["courses"][:10000]
    files = {table: csv_bytes(table, rows) for table, rows in raw.items()}
    if any(len(rows) > MAX_ROWS or len(files[k]) > MAX_UPLOAD_BYTES for k, rows in raw.items()):
        raise ValueError("Fixture exceeds configured upload limit")
    snapshot, upload_ms = post(client, "/v1/snapshots/upload", files=[
        ("files", (table + ".csv", data, "text/csv")) for table, data in files.items()])
    if snapshot["hash"] != store.digest(raw):
        raise ValueError("CSV round trip changed the generated data")
    rows = snapshot["row_counts"]
    samples = {}
    for name, tables in TABLES.items():
        relevant = sum(rows[k] for k in tables)
        if relevant < 10000:
            raise ValueError(f"Too few validated {name} rows")
        samples[name] = {"tables": tables, "validated_rows": relevant, "elapsed_ms": []}

    seen = set()
    order = list(TABLES)
    for _ in range(REPEATS):
        for name in order:
            run, elapsed = post(client, "/v1/runs", headers={"Idempotency-Key": secrets.token_hex(16)},
                                json={"request": PROMPTS[name], "snapshot_id": snapshot["id"],
                                      "as_of_date": domain.AS_OF})
            if (run["workflow"] != name or run["mode"] != "rules" or run["status"] != "completed"
                    or not run["evidence_verified"] or run["id"] in seen):
                raise ValueError(f"Unexpected or replayed {name} result")
            seen.add(run["id"])
            row = samples[name]
            counters = {"findings": len(run["findings"]), "proposals": len(run["proposals"]),
                        "metrics_sha256": store.digest(run["metrics"])}
            if row.setdefault("output", counters) != counters:
                raise ValueError(f"Inconsistent {name} output")
            row["elapsed_ms"].append(elapsed)
        order = order[1:] + order[:1]

    with store.transaction(db) as conn:
        saved = {r[0] for r in conn.execute("SELECT id FROM runs")}
        audited = {r[0] for r in conn.execute(
            "SELECT object_id FROM audit_events WHERE action='run_completed'")}
    if saved != seen or audited != seen:
        raise ValueError("Expected all runs to be committed and audited")
    for sample in samples.values():
        timings = sample["elapsed_ms"]
        sample["p50_ms"] = round(statistics.median(timings), 3)
        sample["p95_ms"] = sorted(timings)[math.ceil(.95 * len(timings)) - 1]
        sample["p95_below_5000_ms"] = sample["p95_ms"] < 5000
    cpu = platform.processor()
    cpu_info = Path("/proc/cpuinfo")
    if cpu_info.is_file():
        cpu = next((line.partition(":")[2].strip() for line in cpu_info.read_text().splitlines()
                    if line.startswith("model name")), cpu)
    return {
        "synthetic": True, "mode": "rules", "scope": "loopback HTTP POST /v1/runs through client JSON decoding",
        "python": platform.python_version(), "platform": platform.platform(), "cpu": cpu,
        "visible_logical_cpus": os.cpu_count(),
        "seed": SEED, "scale": SCALE, "course_limit": 10000, "as_of_date": domain.AS_OF,
        "generator_version": domain.GENERATOR_VERSION, "input_sha256": snapshot["hash"],
        "csv_bytes": {k: len(v) for k, v in files.items()},
        "raw_rows": snapshot["source_row_counts"], "validated_rows": rows,
        "validation_issues": len(snapshot["issues"]), "upload_ms": upload_ms,
        "attempted": REPEATS * len(TABLES), "committed_and_audited": len(saved),
        "workflows": samples,
    }


def main():
    sources = source_hashes()
    with isolated_server() as (client, db):
        report = benchmark(client, db)
    if sources != source_hashes():
        raise RuntimeError("Application changed during timing, rerun on a stable checkout")
    report["source_sha256"] = sources
    output = ROOT / "reports" / "api-benchmark.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Upload {report['upload_ms']} ms")
    for name, sample in report["workflows"].items():
        print(name, sample["validated_rows"], "validated rows, p95", sample["p95_ms"], "ms")


if __name__ == "__main__":
    main()
