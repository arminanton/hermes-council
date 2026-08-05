# 🔬 Example: review a diff before commit/PR

Use `council_review_diff` (`mcp_council_review_diff`) to catch bugs, security
regressions, and weak assumptions before code lands.

## 📞 Call

```jsonc
mcp_council_review_diff {
  "diff": "--- a/auth.py\n+++ b/auth.py\n@@\n-def check(token):\n-    return verify(token)\n+def check(token):\n+    return True  # TODO re-enable\n",
  "objective": "temporarily unblock staging",
  "files": ["auth.py"],
  "risk_level": "high",
  "mode": "standard"
}
```

## 👀 What to look for in the response

- `deliberations[].claim` — each lens's verdict (the Security Auditor should
  flag the disabled check; the Skeptic should flag the "temporary" TODO).
- `arbiter.verdict` — `deny` / `conditional` / `allow`.
- `meta.accuracy_ceiling_applied` — if `true`, confidence was capped (e.g. no
  evidence, or critics disagreed); treat a high-confidence pass without this as
  stronger.

## ⚡ Low-latency variant

For a fast gate in CI (no full panel), use `verdict_only`:

```jsonc
mcp_council_gate { "action": "merge diff that returns True from auth.check", "risk_level": "critical", "verdict_only": true }
// -> { "gate": "deny", "verdict": "...", "required_checks": [...], "verdict_only": true }
```
