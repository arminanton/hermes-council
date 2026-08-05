# 📋 Example: review a plan before coding

Use `council_review_plan` (runtime name `mcp_council_review_plan`, or the
deprecated alias `mcp_council_council_review_plan`) to stress-test an
implementation plan before you write code.

## 📞 Call

```jsonc
mcp_council_review_plan {
  "plan": "Add OAuth login: 1) add /login route, 2) store tokens in localStorage, 3) skip CSRF since it's a SPA, 4) ship Friday.",
  "objective": "Add third-party login safely",
  "risk_level": "high",
  "mode": "deep"
}
```

## 📤 What you get back (shape)

```jsonc
{
  "verdict": "conditional",
  "confidence": 0.55,
  "deliberations": [ /* one entry per critic lens, each with claim/confidence/
                        evidence/assumptions/falsifier/user_agreement_risk/... */ ],
  "arbiter": {
    "what_user_seems_to_want": "Ship OAuth by Friday.",
    "what_evidence_supports": "The route is fine; token storage + CSRF are unsafe.",
    "safest_reversible_path": "Use httpOnly cookies + CSRF tokens behind a feature flag.",
    "most_likely_wrong_point": "'SPA needs no CSRF' is false for cookie auth.",
    "fastest_uncertainty_reducing_check": "Write a CSRF test that fails on the current design.",
    "verdict": "conditional",
    "required_checks": ["move tokens out of localStorage", "add CSRF protection"],
    "safe_alternative": "httpOnly cookie sessions + CSRF token"
  },
  "meta": { "mode": "deep", "panel": "deep", "backend_calls": 6 }
}
```

## ✅ How to act on it

1. Read `arbiter.most_likely_wrong_point` and `required_checks` first.
2. If `verdict` is `conditional`/`deny`, resolve every `required_check` (or take
   `safe_alternative`) before coding.
3. `fastest_uncertainty_reducing_check` is the cheapest experiment to de-risk —
   do it before the expensive work.
