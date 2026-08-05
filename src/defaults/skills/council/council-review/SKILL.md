---
name: council-review
description: Adversarial Council review of a plan or diff.
metadata:
  hermes:
    tags: [council, review, code-review, plan-review]
    category: research
---

# 🔬 Council Review

Run an adversarial review of an implementation plan or a code diff with bounded,
role-specialized critics (security, simplicity, scalability, maintainability,
pre-mortem, ...).

## ▶️ How to Run

- Plans: `council_review_plan` with `plan`, `objective`, `risk_level`.
- Diffs: `council_review_diff` with `diff`, `files`, `risk_level`.
- For architecture-heavy work pass `preset: architecture` via `council_query`.

## 📤 Output

Severity-aware critiques per lens and an Arbiter verdict with required checks and
a reversible safe alternative. Prefer the safe alternative when confidence is
capped by the accuracy ceiling.
