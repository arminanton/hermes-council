# 🚦 Example: gate a risky action + fact-check with evidence

## 🛡️ Safety gate before a destructive action

```jsonc
mcp_council_gate { "action": "DROP TABLE analytics_events on production", "risk_level": "critical" }
// -> { "gate": "deny", "verdict": "...", "required_checks": ["take a backup", "confirm no consumers"], "safe_alternative": "rename + retain for 7 days" }
```

Gate verdicts fail safe: `critical`/`destructive` → `deny`, `low`/`read-only` →
`allow`, everything else → `conditional`. Resolve `required_checks` before
proceeding on a `conditional`.

## 🔍 Fact-check a claim WITH live evidence (SSRF-guarded)

Provide URLs (or put them in the claim) and set `evidence_search`. The engine
fetches the public URLs, scores citation quality, and separates
`verified_sources` (it actually fetched) from model-cited `sources`:

```jsonc
mcp_council_query {
  "question": "Does RFC 6598 reserve 100.64.0.0/10 for carrier-grade NAT? See https://www.rfc-editor.org/rfc/rfc6598",
  "evidence_search": true,
  "preset": "balanced"
}
```

Response adds:

```jsonc
{
  "verdict": "allow",
  "verified_sources": [ { "url": "https://www.rfc-editor.org/rfc/rfc6598", "title": "...", "snippet": "..." } ],
  "citation_scores": [ { "url": "...", "citation_quality": 0.9, "relevance": 1.0, "authority": 0.85 } ],
  "evidence_errors": [],
  "meta": { "citation_quality": 0.86, "evidence_search_used": false }
}
```

Private/loopback/link-local/metadata URLs (e.g. `http://169.254.169.254/...`)
are blocked **before** any request is made and reported under `evidence_errors`.

To allow web search (off by default), set `COUNCIL_EVIDENCE_SEARCH=1` in the
server env.
