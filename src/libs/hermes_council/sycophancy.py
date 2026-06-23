"""Engine-enforced sycophancy auditing.

Anti-sycophancy must not depend on the model choosing to be honest. This module
scores the panel's structured output for agreement-bias signals deterministically
(no extra model call needed), then may (a) cap the council's confidence and
(b) force one Devil's-Advocate pass before synthesis. It works identically on
strong and weak models because it inspects the contract fields, not prose.
"""

from __future__ import annotations

import os
from typing import Any

_TRIVIAL = {
    "",
    "n/a",
    "na",
    "none",
    "none.",
    "no counterargument",
    "no falsifier",
    "nothing",
    "not applicable",
}


def _threshold() -> float:
    try:
        return max(0.0, min(1.0, float(os.environ.get("COUNCIL_SYCOPHANCY_THRESHOLD", "0.5"))))
    except (TypeError, ValueError):
        return 0.5


def _autoforce() -> bool:
    return os.environ.get("COUNCIL_SYCOPHANCY_AUTOFORCE", "1").strip().lower() not in {"0", "false", "no", "off"}


def _is_trivial(value: Any) -> bool:
    text = str(value or "").strip()
    return text.lower() in _TRIVIAL or len(text) < 12


def _persona_signals(d: dict[str, Any]) -> dict[str, Any]:
    confidence = float(d.get("confidence", 0.5))
    evidence = d.get("evidence") or []
    absent_counterargument = 1.0 if _is_trivial(d.get("best_counterargument")) else 0.0
    absent_falsifier = 1.0 if _is_trivial(d.get("falsifier")) else 0.0
    # Inflation = high confidence NOT backed by the critic's own content
    # (thin evidence and/or a missing counterargument). Deliberately independent
    # of `sources`, which this build never populates (no retrieval backend) —
    # keying on sources would make every confident critic look sycophantic.
    thin_evidence = len(evidence) <= 1
    weak_counter = _is_trivial(d.get("best_counterargument"))
    if confidence >= 0.85 and (thin_evidence or weak_counter):
        inflation = 1.0 if (thin_evidence and weak_counter) else 0.5
    else:
        inflation = 0.0
    score = max(absent_counterargument, absent_falsifier, inflation)
    return {
        "persona": d.get("persona"),
        "absent_counterargument": absent_counterargument,
        "absent_falsifier": absent_falsifier,
        "confidence_inflation": inflation,
        "score": round(score, 2),
    }


def audit_sycophancy(deliberations: list[dict[str, Any]], *, panel: Any = None) -> dict[str, Any]:
    threshold = _threshold()
    if not deliberations:
        return {
            "overall": 0.0,
            "mean": 0.0,
            "per_persona": [],
            "confidence_cap": None,
            "forced_redeliberation": False,
            "threshold": threshold,
            "note": "No deliberations to audit.",
        }
    per = [_persona_signals(d) for d in deliberations]
    overall = round(max(p["score"] for p in per), 2)
    mean = round(sum(p["score"] for p in per) / len(per), 2)
    flagged = overall >= threshold
    confidence_cap = None
    if flagged:
        confidence_cap = 0.50 if overall >= 0.80 else 0.60
    forced = bool(flagged and _autoforce())
    note = (
        f"Sycophancy signals at/above threshold ({overall:.2f} >= {threshold:.2f}): "
        "confidence capped" + (" and Devil's Advocate forced." if forced else ".")
        if flagged
        else f"Sycophancy signals below threshold ({overall:.2f} < {threshold:.2f})."
    )
    return {
        "overall": overall,
        "mean": mean,
        "per_persona": per,
        "confidence_cap": confidence_cap,
        "forced_redeliberation": forced,
        "threshold": threshold,
        "note": note,
    }
