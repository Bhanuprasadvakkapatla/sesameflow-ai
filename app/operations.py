"""Operational aggregates only. No requests, evidence, account names or secrets in labels."""
from collections import Counter, defaultdict
import json
from http.client import HTTPException
import logging
import math
import os
from threading import Lock
import time
import urllib.request

from app import ai

LOG = logging.getLogger("uvicorn.error.sesameflow")


def model_mode():
    mode = os.getenv("MODEL_MODE", "rules")
    return mode if mode in {"rules", "local", "ml"} else "rules"


def _model_status():
    """List installed models without generating tokens, following redirects or using a proxy."""
    try:
        url = ai.local_base_url() + "/api/tags"
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), ai.NoRedirect())
        with opener.open(url, timeout=0.5) as response:
            models = json.loads(response.read(131072))["models"]
        target = os.getenv("MODEL_ID", "qwen2.5:1.5b")
        if ":" not in target.rsplit("/", 1)[-1]:
            target += ":latest"
        return "available" if any(model["name"] == target for model in models) else "missing_model"
    except (OSError, HTTPException, KeyError, TypeError, ValueError, OverflowError):
        return "unavailable"


class Operations:
    """Process-local request counters and a bounded, cached local readiness probe."""

    def __init__(self):
        self._counts: Counter[str] = Counter()
        self._lock = Lock()
        self._probe_lock = Lock()
        self._expires = 0.0
        self._status = "unavailable"

    def provider_status(self):
        if model_mode() != "local":
            return "not_required"
        with self._probe_lock:
            if time.monotonic() >= self._expires:
                self._status = _model_status()
                self._expires = time.monotonic() + 10
            return self._status

    def observe(self, request, status):
        if not request.url.path.startswith("/v1/"):
            return
        if 400 <= status < 500:
            with self._lock:
                self._counts[str(status)] += 1
        # Only use the server-defined route template, never raw paths or query strings.
        event = {"route": getattr(request.scope.get("route"), "path", "unmatched"),
                 "status": status}
        for key in ("run_id", "proposal_id"):
            identifier = getattr(request.state, key, None)
            if identifier:
                event[key] = identifier
        LOG.info(json.dumps(event, separators=(",", ":")))

    def report(self, conn):
        with self._lock:
            blocked = dict(self._counts)
        groups = defaultdict(list)
        findings: Counter[tuple[str, str]] = Counter()
        runs = completed = fallbacks = 0
        # Extract just the scalar dimensions, including runs persisted by earlier releases.
        for workflow, mode, status, duration, count in conn.execute("""
            SELECT json_extract(payload,'$.workflow'), json_extract(payload,'$.mode'),
                   json_extract(payload,'$.status'), json_extract(payload,'$.latency_ms'),
                   json_array_length(payload,'$.findings') FROM runs
        """):
            runs += 1
            fallbacks += int(mode == "rules_fallback")
            if status == "completed":
                completed += 1
                groups[workflow, mode].append(duration)
                findings[workflow, mode] += count

        summaries = []
        for (workflow, mode), samples in sorted(groups.items()):
            samples.sort()
            # Nearest-rank percentiles and non-cumulative histogram buckets in milliseconds.
            histogram = dict.fromkeys(("lt_100", "100_to_lt_1000", "1000_to_lt_5000", "gte_5000"), 0)
            for ms in samples:
                bucket = ("lt_100" if ms < 100 else "100_to_lt_1000" if ms < 1000
                          else "1000_to_lt_5000" if ms < 5000 else "gte_5000")
                histogram[bucket] += 1
            summaries.append({
                "workflow": workflow, "mode": mode, "runs": len(samples),
                "findings": findings[workflow, mode],
                "p50_ms": samples[math.ceil(len(samples) * .50) - 1],
                "p95_ms": samples[math.ceil(len(samples) * .95) - 1],
                "histogram": histogram,
            })
        counts = dict(conn.execute("SELECT decision, COUNT(*) FROM decisions GROUP BY decision"))
        approved, rejected = counts.get("approve", 0), counts.get("reject", 0)
        applied = conn.execute("SELECT COUNT(*) FROM proposals WHERE status='applied'").fetchone()[0]
        return {
            "runs": runs, "completed": completed, "clarifications": runs - completed,
            "findings": sum(findings.values()), "fallbacks": fallbacks,
            "approved": approved, "rejected": rejected, "applied": applied,
            "acceptance_rate": approved / (approved + rejected) if approved + rejected else None,
            "blocked_requests": sum(blocked.values()), "blocked_by_status": blocked,
            "groups": summaries,
        }
