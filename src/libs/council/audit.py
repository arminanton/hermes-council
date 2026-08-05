from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .paths import get_paths


def write_audit(event: str, payload: dict[str, Any]) -> Path:
    paths = get_paths()
    paths.audit_dir.mkdir(parents=True, exist_ok=True)
    path = paths.audit_dir / "council-events.jsonl"
    record = {"event": event, "payload": payload}
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    return path


# --------------------------------------------------------------------------- #
# Durable run-cache inspection (the daemon persists every verdict here)        #
# --------------------------------------------------------------------------- #
def _runs_dir() -> Path:
    return get_paths().workspace / "runs"


def load_runs() -> list[dict[str, Any]]:
    """Load all persisted run records (newest first)."""
    out: list[dict[str, Any]] = []
    d = _runs_dir()
    if not d.exists():
        return out
    for p in d.glob("*.json"):
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except Exception:
            continue
    out.sort(key=lambda r: float(r.get("cached_at", 0)), reverse=True)
    return out


def show_run(key: str) -> dict[str, Any] | None:
    """Return the full cached record for a run key (exact or prefix match)."""
    p = _runs_dir() / f"{key}.json"
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return None
    for rec in load_runs():
        if str(rec.get("key", "")).startswith(key):
            return rec
    return None


def run_stats() -> dict[str, Any]:
    """Aggregate calibration/usage stats over the durable run cache."""
    runs = load_runs()
    by_verdict: dict[str, int] = {}
    by_mode: dict[str, int] = {}
    by_tool: dict[str, int] = {}
    confidences: list[float] = []
    ceiling_hits = 0
    errors = 0
    for r in runs:
        if r.get("status") == "error":
            errors += 1
        res = r.get("result") or {}
        if isinstance(res, dict):
            v = str(res.get("verdict", res.get("gate", "?")))
            by_verdict[v] = by_verdict.get(v, 0) + 1
            meta = res.get("meta", {}) if isinstance(res.get("meta"), dict) else {}
            if meta.get("accuracy_ceiling_applied") or (res.get("arbiter", {}) or {}).get("accuracy_ceiling_applied"):
                ceiling_hits += 1
            if isinstance(res.get("confidence"), (int, float)):
                confidences.append(float(res["confidence"]))
        by_mode[str(r.get("mode", "?"))] = by_mode.get(str(r.get("mode", "?")), 0) + 1
        by_tool[str(r.get("tool", "?"))] = by_tool.get(str(r.get("tool", "?")), 0) + 1
    n = len(runs)
    mean_conf = round(sum(confidences) / len(confidences), 4) if confidences else None
    return {
        "total_runs": n,
        "errors": errors,
        "mean_confidence": mean_conf,
        "accuracy_ceiling_rate": round(ceiling_hits / n, 4) if n else 0.0,
        "by_verdict": dict(sorted(by_verdict.items(), key=lambda kv: -kv[1])),
        "by_mode": by_mode,
        "by_tool": by_tool,
    }
