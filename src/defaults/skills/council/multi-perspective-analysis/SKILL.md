---
name: multi-perspective-analysis
description: Run a multi-persona Council review on your own model.
metadata:
  hermes:
    tags: [council, review, decision, anti-sycophancy]
    category: research
---

# 🎭 Multi-perspective Council Analysis

Convene the Council — independent single-lens critics (Advocate, Skeptic,
Oracle, Contrarian, ...) plus a separate Arbiter — when a decision benefits from
adversarial pressure instead of one agreeable answer. The SAME model wears each
persona via isolated, stateless calls, so this works with a single subscription;
provider diversity is optional escalation, not a prerequisite.

## 🎯 When to Use

- High-stakes or irreversible decisions, plans, or claims.
- You suspect the assistant is agreeing with you rather than being correct.
- You want a verdict with an explicit accuracy ceiling and next checks.

## ▶️ How to Run

Call the `council` MCP tool `council_query`:

- `mode`: `standard` (truth panel), `fast` (skeptic+arbiter), or `deep` (adds a
  second arbiter pass).
- `preset`: `adversarial`, `architecture`, `security`, `product`, `research`.
- `panel` / `personas`: select an explicit bounded set.
- `peer_review: true`: anonymous A/B/C ranking (Borda) before synthesis.

Default to bounded panels. Do NOT run every registered persona unless asked.

## 📤 Output

A verdict (`allow` / `deny` / `conditional`), a capped confidence, per-critic
claims with falsifiers and counterarguments, and the Arbiter's required checks
and safe alternative. Treat low confidence + applied accuracy ceiling as a
signal to verify before acting.
