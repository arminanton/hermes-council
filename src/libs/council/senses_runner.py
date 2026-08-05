"""Senses runner — the engine that SELECTS + RUNS modal probes and returns receipts.

This is the Council-side engine half of the observe-reality verification loop. It is
agent-agnostic: it takes a frozen acceptance contract (+ the model's completion claim)
and plain config values, derives a modal probe plan via :mod:`selector`, runs each probe
itself (:func:`probes.run_probe` — engine-run, never the model), and returns receipts in
the :class:`verification.Receipt` shape so the existing ``run_council`` receipt path and
the per-criterion judge consume them unchanged.

The autopilot side keeps only a thin adapter (``agent.autopilot.probe_loop``) that maps
``agent._autopilot_*`` knobs onto :func:`run_probe_plan`'s keyword args and persists the
ADR ``could-not-observe`` notes. Everything that OBSERVES lives here, next to
``evidence.py`` — the Council is the brain that gathers evidence and judges on it.

Fail-soft end-to-end: any failure returns ``([], [])`` and never raises. The probes
themselves no-op cleanly when their backends are absent, so running them is always safe.
"""

from __future__ import annotations

import logging
import os
import time
from datetime import datetime, timezone
from typing import Optional

from . import probes as _probes
from . import selector as _selector
from . import verification as _verification

logger = logging.getLogger(__name__)

# map a ProbeReceipt status → the verification.Receipt status vocabulary the
# gap-closure machinery understands (pass | fail | error | skipped). A DOWNGRADE
# (unobservable/unavailable) is recorded as 'skipped' so it NEVER counts as either
# satisfied or failed — it routes the criterion to the Council's text judgment.
_STATUS_MAP = {
    _probes.PASS: "pass",
    _probes.FAIL: "fail",
    _probes.ERROR: "error",
    _probes.UNAVAILABLE: "skipped",
    _probes.UNOBSERVABLE_STATUS: "skipped",
}

DEFAULT_BUDGET_S = 120.0
DEFAULT_PER_PROBE_TIMEOUT_S = 60.0


def to_verification_receipt(pr: "_probes.ProbeReceipt") -> "_verification.Receipt":
    """Convert a ProbeReceipt into the verification.Receipt shape (so the existing
    judge/gap-closure path consumes it unchanged)."""
    status = _STATUS_MAP.get(pr.status, "error")
    detail = (pr.detail or "")[:400]
    return _verification.Receipt(
        criterion_id=pr.criterion_id,
        command=f"probe:{pr.kind} {pr.summary}"[:200],
        status=status,
        exit_code=0 if status == "pass" else (1 if status == "fail" else None),
        stdout_tail=pr.summary[:400],
        stderr_tail=detail if status in ("fail", "error") else "",
        duration_s=0.0,
        ran_at=pr.ran_at or datetime.now(timezone.utc).isoformat(),
    )


def run_probe_plan(
    contract,
    final_response: str,
    *,
    workdir: Optional[str] = None,
    budget_s: float = DEFAULT_BUDGET_S,
    per_probe_timeout_s: float = DEFAULT_PER_PROBE_TIMEOUT_S,
) -> tuple:
    """Select + run the modal probe plan; return ``(probe_receipts, downgrades)``.

    ``contract`` is a frozen :class:`contract.AcceptanceContract`; ``final_response`` is
    the model's completion claim (probed for the manufactured-independence bypass).
    ``probe_receipts`` are :class:`verification.Receipt` objects (mergeable into a
    :class:`verification.VerificationReport`). ``downgrades`` is a list of
    ``(criterion_id, kind, reason)`` for the could-not-observe note. Never raises.
    """
    try:
        plan = list(_selector.select_probes(contract))
    except Exception as exc:  # noqa: BLE001
        logger.debug("council senses: probe selection failed (%s)", exc)
        plan = []
    # ALSO probe the model's own completion claim (the bypass-killer): a claim like
    # "a subagent independently confirmed it" becomes a cmx_provenance probe.
    try:
        plan.extend(_selector.select_probes_for_claim(final_response, criterion_id="_claim"))
    except Exception as exc:  # noqa: BLE001
        logger.debug("council senses: claim-probe selection failed (%s)", exc)
    if not plan:
        return ([], [])

    # The {verify:} COMMAND domain belongs to the verification harness (which enforces
    # the operator's execution opt-in + allowlist). The modal probe layer owns
    # OBSERVATION only, so drop process-kind specs here to avoid (a) double-running a
    # check the harness already runs and (b) bypassing the verification_exec gate.
    plan = [s for s in plan if s.kind != _probes.PROCESS]
    if not plan:
        return ([], [])

    wd = workdir or os.environ.get("AUTOPILOT_VERIFICATION_WORKDIR", "") or os.getcwd()
    spent = 0.0
    receipts: list = []
    downgrades: list = []
    # re-entrancy: a probe that shells out inherits AUTOPILOT_VERIFICATION=1, so nested
    # probe runs suppress themselves (same guard as the verification harness).
    if os.environ.get("AUTOPILOT_VERIFICATION", "").strip() == "1":
        return ([], [])
    for spec in plan:
        if spent >= budget_s:
            downgrades.append((spec.criterion_id, spec.kind, "probe budget exhausted"))
            continue
        started = time.monotonic()
        remaining = max(1.0, min(per_probe_timeout_s, budget_s - spent))
        pr = _probes.run_probe(spec, timeout=remaining, workdir=wd)
        spent += time.monotonic() - started
        if pr.is_downgrade:
            downgrades.append((spec.criterion_id, spec.kind, pr.summary))
        receipts.append(to_verification_receipt(pr))
        logger.info("council senses: probe %s[%s] -> %s", spec.kind, spec.criterion_id, pr.status)
    return (receipts, downgrades)


def merge_into_report(report, probe_receipts: list) -> None:
    """Append probe receipts to an existing VerificationReport in place, and mark it
    enabled if probes produced anything (so the downstream 'use_structured' path fires
    on observation even when there were no {verify:} commands)."""
    if not probe_receipts:
        return
    report.receipts.extend(probe_receipts)
    report.enabled = True
    extra = f"; +{len(probe_receipts)} modal probe(s)"
    report.note = (report.note or "") + extra
