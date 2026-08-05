---
name: council-verify
description: Stress-test a claim or fact with the Council.
metadata:
  hermes:
    tags: [council, verify, fact-check, anti-sycophancy]
    category: research
---

# ✅ Council Verify

Fact-check or stress-test a single claim before you rely on it. Use when a
statement sounds authoritative but is unverified, or when agreement bias is a
risk.

## ▶️ How to Run

Call the `council` MCP tool `council_review_claim` with `claim` (and optional
`context`). For deeper scrutiny set `mode: deep`.

## 📤 Output

Per-critic evidence, falsifiers, and the strongest counterargument, plus an
Arbiter verdict with an accuracy ceiling: a polished claim with weak or missing
evidence cannot earn high confidence. Verify the listed checks before acting.
