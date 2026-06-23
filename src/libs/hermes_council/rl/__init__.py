"""RL / evaluator interface for Hermes Council.

Exposes the Council as a reward + preference-pair signal source for evaluator
and training workflows (DPO, reward modeling). Mirrors and extends the original
hermes-council ``rl.evaluator`` API:

    from hermes_council.rl import CouncilEvaluator
    ev = CouncilEvaluator(mode="standard")
    verdict = ev.evaluate(content="...", question="...", criteria=["safety"])
    reward = ev.normalized_reward(verdict)     # float in [-1, 1]
    pairs  = ev.dpo_pairs(verdict.raw)         # [{prompt, chosen, rejected, margin}]

Unlike the original (a fixed 5-persona run), this evaluator rides the full
Council pipeline — panels/presets, peer review, the accuracy ceiling, and the
sycophancy audit — so the reward is better calibrated and the preference pairs
carry real ranking signal.
"""

from .evaluator import CouncilEvaluator, EvalVerdict

__all__ = ["CouncilEvaluator", "EvalVerdict"]
