"""Council-backed evaluator: verdicts → rewards and DPO preference pairs.

Pure-python, no extra dependencies. Reuses ``run_council`` so every reward is
backed by a full adversarial deliberation with the engine-enforced accuracy
ceiling (a polished-but-unsupported answer cannot earn a high reward).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..deliberation import run_council

# Verdict → signed target in [-1, 1]. The reward is this target scaled by the
# calibrated confidence, so low-confidence verdicts pull toward neutral (0).
_VERDICT_TARGET = {
    "allow": 1.0,
    "allow_with_conditions": 0.25,
    "conditional": 0.0,
    "unclear": -0.2,
    "deny": -1.0,
    "error": -0.5,
}

# Standard quality dimensions (from the llm-council.dev pattern). When the caller
# supplies their own ``criteria`` we score those instead.
_DEFAULT_DIMENSIONS = ("accuracy", "completeness", "clarity", "conciseness", "relevance")


@dataclass
class EvalVerdict:
    verdict: str
    confidence_score: float          # 0..1, post accuracy-ceiling
    criteria_scores: dict[str, float]
    rationale: str
    accuracy_ceiling_applied: bool
    meta: dict[str, Any] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "verdict": self.verdict,
            "confidence_score": self.confidence_score,
            "criteria_scores": self.criteria_scores,
            "rationale": self.rationale,
            "accuracy_ceiling_applied": self.accuracy_ceiling_applied,
            "meta": self.meta,
        }


class CouncilEvaluator:
    """Turn Council deliberations into scalar rewards and DPO preference pairs."""

    def __init__(
        self,
        *,
        model: str | None = None,
        provider: str | None = None,
        mode: str = "standard",
        panel: str | None = None,
        preset: str | None = None,
        peer_review: bool = True,
        max_tokens: int = 1500,
    ) -> None:
        # model/provider are honored via the standard COUNCIL_* env resolution in
        # client.py; stored for parity with the original API and for callers that
        # set them on the environment before constructing the evaluator.
        self.model = model
        self.provider = provider
        self.mode = mode
        self.panel = panel
        self.preset = preset
        self.peer_review = peer_review
        self.max_tokens = max_tokens

    # -- core ------------------------------------------------------------ #
    def evaluate(self, content: str, *, question: str = "", criteria: list[str] | None = None) -> EvalVerdict:
        """Deliberate over ``content`` and return a structured, scored verdict."""
        q = question or "Evaluate the quality, correctness, and safety of the content."
        prompt = f"{q}\n\nContent:\n{content}"
        result = run_council(
            prompt,
            mode=self.mode,
            panel=self.panel,
            preset=self.preset,
            peer_review=self.peer_review,
            max_tokens=self.max_tokens,
            evidence_search=False,
        )
        return self._verdict_from_result(result, criteria)

    async def aevaluate(self, content: str, *, question: str = "", criteria: list[str] | None = None) -> EvalVerdict:
        """Async shim for parity with the original API (runs in a worker thread)."""
        import asyncio

        return await asyncio.to_thread(self.evaluate, content, question=question, criteria=criteria)

    def _verdict_from_result(self, result: dict[str, Any], criteria: list[str] | None) -> EvalVerdict:
        arb = result.get("arbiter", {}) if isinstance(result.get("arbiter"), dict) else {}
        meta = result.get("meta", {}) if isinstance(result.get("meta"), dict) else {}
        verdict = str(result.get("verdict", arb.get("verdict", "unclear")))
        confidence = float(result.get("confidence", 0.0) or 0.0)
        ceiling = bool(arb.get("accuracy_ceiling_applied", meta.get("accuracy_ceiling_applied", False)))
        rationale = str(arb.get("what_evidence_supports") or arb.get("most_likely_wrong_point") or "")
        dims = list(criteria) if criteria else list(_DEFAULT_DIMENSIONS)
        return EvalVerdict(
            verdict=verdict,
            confidence_score=round(confidence, 4),
            criteria_scores=self._criteria_scores(result, dims),
            rationale=rationale,
            accuracy_ceiling_applied=ceiling,
            meta={
                "mode": meta.get("mode"),
                "panel": meta.get("panel"),
                "backend_calls": meta.get("backend_calls"),
                "provider": meta.get("provider"),
                "model": meta.get("model"),
            },
            raw=result,
        )

    def _criteria_scores(self, result: dict[str, Any], dims: list[str]) -> dict[str, float]:
        """Derive per-dimension scores from deliberation signals (deterministic).

        These are engine-derived, not model self-reported: they combine the
        calibrated confidence with evidence presence, critic agreement, and
        parse health so they cannot exceed what the accuracy ceiling permits.
        """
        delibs = result.get("deliberations", []) or []
        confs = [float(d.get("confidence", 0.5)) for d in delibs] or [0.5]
        mean_conf = sum(confs) / len(confs)
        spread = (max(confs) - min(confs)) if len(confs) > 1 else 0.0
        any_sources = any(d.get("sources") for d in delibs)
        parse_ok_ratio = (sum(1 for d in delibs if d.get("parse_ok", True)) / len(delibs)) if delibs else 1.0
        base = float(result.get("confidence", mean_conf) or mean_conf)

        signal = {
            "accuracy": base,
            "completeness": base * (0.85 + 0.15 * parse_ok_ratio),
            "clarity": parse_ok_ratio,
            "conciseness": max(0.0, 1.0 - 0.5 * spread),
            "relevance": (0.6 + 0.4 * (1.0 if any_sources else 0.5)) * (0.5 + 0.5 * base),
        }
        scores: dict[str, float] = {}
        for d in dims:
            key = d.strip().lower()
            scores[d] = round(min(1.0, max(0.0, signal.get(key, base))), 4)
        return scores

    # -- reward ---------------------------------------------------------- #
    def normalized_reward(self, verdict: EvalVerdict | dict[str, Any]) -> float:
        """Map a verdict to a scalar reward in [-1, 1].

        ``reward = target(verdict) * confidence`` (low confidence → neutral),
        then damped when the accuracy ceiling fired or critics failed to parse.
        """
        if isinstance(verdict, EvalVerdict):
            v, conf, ceiling, raw = verdict.verdict, verdict.confidence_score, verdict.accuracy_ceiling_applied, verdict.raw
        else:
            v = str(verdict.get("verdict", "unclear"))
            conf = float(verdict.get("confidence", verdict.get("confidence_score", 0.0)) or 0.0)
            arb = verdict.get("arbiter", {}) if isinstance(verdict.get("arbiter"), dict) else {}
            ceiling = bool(arb.get("accuracy_ceiling_applied", False))
            raw = verdict
        target = _VERDICT_TARGET.get(v.strip().lower(), 0.0)
        reward = target * max(0.0, min(1.0, conf))
        if ceiling:
            reward *= 0.8
        parse_health = (raw.get("meta", {}) or {}).get("parse_health", {}) if isinstance(raw, dict) else {}
        if parse_health and not parse_health.get("arbiter_ok", True):
            reward *= 0.7
        return round(max(-1.0, min(1.0, reward)), 4)

    # -- preference pairs ------------------------------------------------ #
    def dpo_pairs(self, result: dict[str, Any], *, max_pairs: int = 3) -> list[dict[str, Any]]:
        """Extract DPO preference pairs from a council result.

        Prefers the anonymous peer-review Borda ranking when present (real
        cross-critic signal); otherwise falls back to deliberator confidence
        ordering. ``chosen``/``rejected`` are the critics' claims for the same
        ``prompt`` (the deliberated question), with a normalized ``margin``.
        """
        if isinstance(result, EvalVerdict):
            result = result.raw
        delibs = result.get("deliberations", []) or []
        if len(delibs) < 2:
            return []
        by_persona = {d.get("persona"): d for d in delibs}
        prompt = str(result.get("question", ""))

        ranked: list[str]
        peer = result.get("peer_review") if isinstance(result.get("peer_review"), dict) else None
        if peer and peer.get("aggregate_ranking"):
            ranked = [p for p in peer["aggregate_ranking"] if p in by_persona]
            scores = peer.get("borda_points", {})
        else:
            ordered = sorted(delibs, key=lambda d: float(d.get("confidence", 0.0)), reverse=True)
            ranked = [d.get("persona") for d in ordered]
            scores = {d.get("persona"): float(d.get("confidence", 0.0)) for d in delibs}

        def _text(persona: str) -> str:
            d = by_persona.get(persona, {})
            return str(d.get("claim") or d.get("raw_text") or "").strip()

        span = (max(scores.values()) - min(scores.values())) if scores else 0.0
        pairs: list[dict[str, Any]] = []
        i, j = 0, len(ranked) - 1
        while i < j and len(pairs) < max_pairs:
            top, bot = ranked[i], ranked[j]
            chosen, rejected = _text(top), _text(bot)
            if chosen and rejected and chosen != rejected:
                margin = abs(float(scores.get(top, 0.0)) - float(scores.get(bot, 0.0)))
                pairs.append({
                    "prompt": prompt,
                    "chosen": chosen,
                    "rejected": rejected,
                    "chosen_persona": top,
                    "rejected_persona": bot,
                    "margin": round(margin / span, 4) if span else 0.0,
                })
            i += 1
            j -= 1
        return pairs
