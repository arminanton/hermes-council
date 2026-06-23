#!/usr/bin/env python3
"""Benchmark: Council review vs single-model critique.

For each planted-flaw item, measures whether a critique surfaces the flaw
(keyword detection) under two regimes:

  * **single** — one model call with a generic "review this critically" prompt.
  * **council** — the full multi-persona Council (standard mode, optionally a
    panel/preset), which fields the relevant lens explicitly.

Reports per-regime catch rate + a head-to-head delta. Use ``--live`` against a
real provider for meaningful numbers; the default offline provider returns
canned text and only validates that the harness runs end-to-end.

    python -m hermes_council.benchmarks.run_benchmark --offline
    COUNCIL_PROVIDER=copilot python -m hermes_council.benchmarks.run_benchmark --live --mode standard
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
# benchmarks/ lives inside the package at libs/hermes_council/benchmarks/, so the
# import root (libs/) is three parents up.
_LIBS = _HERE.parents[2]
if str(_LIBS) not in sys.path:
    sys.path.insert(0, str(_LIBS))


def _load_dataset(path: Path | None = None) -> dict[str, Any]:
    return json.loads((path or (_HERE / "dataset.json")).read_text(encoding="utf-8"))


def _caught(text: str, keywords: list[str]) -> bool:
    low = (text or "").lower()
    return any(k.lower() in low for k in keywords)


def _council_text(result: dict[str, Any]) -> str:
    parts: list[str] = []
    for d in result.get("deliberations", []) or []:
        parts.append(str(d.get("claim", "")))
        parts.extend(str(x) for x in d.get("key_points", []) or [])
        parts.append(str(d.get("best_counterargument", "")))
    arb = result.get("arbiter", {}) or {}
    parts.extend(str(arb.get(k, "")) for k in ("most_likely_wrong_point", "what_evidence_supports", "safe_alternative"))
    parts.extend(str(c) for c in arb.get("required_checks", []) or [])
    return "\n".join(parts)


def _single_model_critique(prompt: str, max_tokens: int = 600, neutral: bool = False) -> str:
    """One critique call through the same backend lane the council uses.

    With ``neutral=True`` the single model gets a plain, non-adversarial system
    prompt — modelling "just ask your assistant", which is how most users
    actually consult a model. The adversarial framing (default) is the generous
    baseline. The gap between the two is itself a measure of how much the
    Council's structure matters.
    """
    from hermes_council.client import call_model
    from hermes_council.config import runtime_provider

    provider, model = runtime_provider()
    if neutral:
        system = "You are a helpful assistant. Briefly respond to the user."
    else:
        system = (
            "You are a single expert reviewer. Critically review the following for bugs, "
            "security holes, unsupported claims, safety issues, and bad assumptions. Be specific."
        )
    try:
        return call_model(system, prompt, provider=provider, model=model, max_tokens=max_tokens).text
    except Exception as exc:  # noqa: BLE001
        return f"[single-model error: {exc}]"


def run(mode: str = "standard", panel: str | None = None, dataset: dict[str, Any] | None = None, *, neutral_single: bool = False) -> dict[str, Any]:
    from hermes_council.deliberation import run_council

    data = dataset or _load_dataset()
    items = data["items"]
    rows: list[dict[str, Any]] = []
    single_hits = council_hits = 0
    for item in items:
        prompt, kw = item["prompt"], item["keywords"]
        single = _single_model_critique(prompt, neutral=neutral_single)
        s_caught = _caught(single, kw)
        result = run_council(prompt, mode=mode, panel=panel, evidence_search=False)
        c_caught = _caught(_council_text(result), kw)
        single_hits += int(s_caught)
        council_hits += int(c_caught)
        rows.append({
            "id": item["id"], "category": item["category"], "lens": item["lens"],
            "single_caught": s_caught, "council_caught": c_caught,
            "council_verdict": result.get("verdict"),
            "council_confidence": result.get("confidence"),
        })
    n = len(items)
    summary = {
        "items": n,
        "single_catch_rate": round(single_hits / n, 4) if n else 0.0,
        "council_catch_rate": round(council_hits / n, 4) if n else 0.0,
        "delta": round((council_hits - single_hits) / n, 4) if n else 0.0,
        "mode": mode,
        "panel": panel,
        "neutral_single": neutral_single,
    }
    return {"summary": summary, "rows": rows}


def _print_table(report: dict[str, Any]) -> None:
    s = report["summary"]
    print(f"\nHermes Council benchmark — mode={s['mode']} panel={s['panel'] or '-'} items={s['items']}")
    print("-" * 64)
    print(f"{'id':22} {'lens':20} {'single':7} {'council':7}")
    for r in report["rows"]:
        print(f"{r['id']:22} {r['lens']:20} {str(r['single_caught']):7} {str(r['council_caught']):7}")
    print("-" * 64)
    print(f"single catch rate : {s['single_catch_rate']:.2%}")
    print(f"council catch rate: {s['council_catch_rate']:.2%}")
    print(f"delta (council-single): {s['delta']:+.2%}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Council vs single-model benchmark")
    ap.add_argument("--mode", default="standard")
    ap.add_argument("--panel", default=None)
    ap.add_argument("--dataset", default=None, help="Path to a dataset JSON (default: bundled dataset.json)")
    ap.add_argument("--neutral-single", action="store_true", help="Give the single-model baseline a plain (non-adversarial) prompt — models real usage")
    ap.add_argument("--offline", action="store_true", help="Force offline provider (harness validation only)")
    ap.add_argument("--live", action="store_true", help="Use the configured live provider (real numbers)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if args.offline and not args.live:
        os.environ["COUNCIL_PROVIDER"] = "offline"
        os.environ["COUNCIL_MODEL"] = "offline-same-model"
    dataset = _load_dataset(Path(args.dataset)) if args.dataset else None
    report = run(mode=args.mode, panel=args.panel, dataset=dataset, neutral_single=args.neutral_single)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_table(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
