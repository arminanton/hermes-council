---
name: council-gate
description: Fast safety gate before a risky action.
metadata:
  hermes:
    tags: [council, gate, safety, preflight]
    category: security
---

# 🚦 Council Gate

A fast, fail-safe check before a risky or irreversible action (deletes,
deploys, schema changes, credential edits).

## ▶️ How to Run

- Quick: `council_gate` with `action`, `context`, `risk_level`.
- Structured: `council_preflight` with `action`, `checks`, `risk_level`.

Gate verdicts fail safe: `critical`/`destructive` -> `deny`, `low`/`read-only`
-> `allow`, everything else -> `conditional`. Resolve required checks before
proceeding on a `conditional`.
