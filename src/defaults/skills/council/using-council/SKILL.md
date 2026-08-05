---
name: using-council
description: Call the Council for adversarial review and verdicts.
metadata:
  hermes:
    tags: [council, review, decision, anti-sycophancy, gate]
    category: research
    related_skills: [council-gate, council-review, council-verify, multi-perspective-analysis]
---

# 🏛️ Using Council

The Council is an adversarial deliberation layer: it forces multiple
independent critic personas to argue, then a separate Arbiter synthesizes a
calibrated, structured verdict. Use it before you ship a plan, change code,
accept a claim, or take a risky action — when being *confidently wrong* is
expensive. It is not a chat model and not a search engine; it returns
structured JSON verdicts, not prose.

**It verifies, not just argues.** Outside `fast` mode, the Council runs a
two/three-pass loop: the personas surface what they cannot confirm, then the
engine runs ONE unbiased verifier over those open items — a real tool-using
agent (reads files / runs read-only shell / fetches URLs) on the `copilot`/`codex`
lanes, or web-search verification on the `hermes`/text lanes — and the personas
re-decide on the findings. So a `query`/`review_*` verdict is grounded in an
actual check where one was possible, not just cross-model opinion. The findings
come back under `result["verification"]`. (Disable with `COUNCIL_VERIFIER=0`.)

## 🎯 When to Use

- **Before a risky/irreversible action** (deploy, migration, delete, credential
  edit, public message) → `council_gate` / `council_preflight`.
- **Before coding or merging** → `council_review_plan` / `council_review_diff`.
- **When you suspect you're being agreed with too easily** (sycophancy) →
  `council_query` with the `anti_sycophancy` panel.
- **To choose between options** → `council_decision`.
- **To fact-check or stress-test a claim** → `council_review_claim`.
- **To grade content quality** (specs, research, answers) → `council_evaluate`.

Do NOT use it for routine questions, code you can just write, or anything where
the latency/token cost outweighs the value. Council calls take real time
(seconds to minutes) because each persona is a full model call.

## 🔧 Prerequisites

- The `council` MCP server must be configured in `~/.hermes/config.yaml`
  (`mcp_servers.council`). Tools then appear with the server prefix, e.g.
  `mcp_council_query`, `mcp_council_gate` (the legacy double-prefixed
  `mcp_council_council_*` aliases remain for back-compat).
- A working model/provider for the council's backend lane (the `hermes` lane
  reuses your configured Hermes model; CLI lanes use codex/copilot/gemini).
- Optional: install the persona profiles for Kanban orchestration
  (`council install`). Not required for the MCP tools.

## ⚡ Quick Reference

| Tool | Use it for | Key args |
|------|-----------|----------|
| `council_query` | General adversarial deliberation | `question`, `mode`, `panel`, `preset`, `peer_review`, `personas` |
| `council_gate` | Fast allow/deny before an action | `action`, `risk_level`, `context` |
| `council_preflight` | Gate with explicit checks | `action`, `checks`, `risk_level` |
| `council_review_plan` | Stress-test an implementation plan | `plan`, `objective`, `risk_level` |
| `council_review_diff` | Review a code diff | `diff`, `files`, `risk_level` |
| `council_review_claim` | Fact-check / stress-test a claim | `claim`, `context` |
| `council_decision` | Compare options, recommend one | `options`, `decision_context`, `criteria` |
| `council_evaluate` | Grade content quality | `content`, `criteria` |

### Modes (breadth/cost)

| Mode | Panel | Cost | Use |
|------|-------|------|-----|
| `fast` | 1 critic + Arbiter | cheapest | routine pre-checks, gates |
| `standard` | 3 critics + Arbiter | normal | default review |
| `deep` | 4 critics + 2nd Arbiter pass | highest | high-stakes, contentious calls |

### Panels (curated lenses — pass `panel=`)

- `truth` — Skeptic + Oracle + Advocate (+ Arbiter)
- `anti_sycophancy` — Skeptic, Devil's Advocate, Assumption Hunter, Evidence Auditor, Pre-mortem, Sycophancy Auditor; second pass
- `architecture` — Security, Simplicity, Scalability, Maintainability, DX
- `ship_gate` / `ship_gate_audited` — Security, Compliance, Pre-mortem, Oracle (+ Evidence Auditor), Sycophancy Auditor
- `product_strategy` — Business Strategist, User Advocate, Design Critic, Innovation Explorer, Budget Hawk
- `research_review` — Methodologist, Harsh Referee, Evidence Auditor, Assumption Hunter, Oracle

### Presets (aliases — pass `preset=`)

`balanced`→truth, `security`→ship_gate, `arch`→architecture,
`product`→product_strategy, `research`→research_review, `adversarial`→anti_sycophancy.

## 📋 Procedure

1. **Pick the narrowest tool.** A gate before an action; a plan/diff reviewer
   before code; `council_query` only for open questions.
2. **Pick breadth deliberately.** Default `standard`. Use `fast` for cheap
   gates, `deep` only when the decision is contentious or costly to get wrong.
3. **Choose a panel/preset when the topic is specialized** (security, product,
   research). Otherwise the mode's default panel is fine. Never hand-list 20
   personas — panels exist to keep runs bounded.
4. **Add `peer_review=true` for hard decisions.** Personas anonymously rank each
   other (Borda); the Arbiter receives the aggregate + disagreement map. Costs
   one extra round but adds real debate pressure.
5. **Read the structured verdict, not just the headline.** Deliberators return
   `claim/confidence/evidence/assumptions/falsifier/user_agreement_risk/
   best_counterargument`. The Arbiter separates *what the user wants* from *what
   the evidence supports*, names the *most-likely-wrong point*, and gives the
   *fastest uncertainty-reducing check*. Act on that last field first.
6. **Respect the accuracy ceiling.** When evidence is thin or critics disagree,
   the council caps confidence on purpose. A high-confidence verdict with no
   sources is a red flag the council will flag for you.
7. **On a `conditional`/`deny` gate**, resolve `required_checks` (or take the
   `safe_alternative`) before proceeding. Do not override a `deny` silently.

## 💡 Example Calls

```jsonc
// Cheap safety gate before a destructive action
council_gate { "action": "drop the analytics_events table", "risk_level": "critical" }

// Anti-sycophancy stress test of your own conclusion
council_query { "question": "Is rewriting this service in Rust the right call?",
                "preset": "adversarial", "peer_review": true }

// Plan review before coding
council_review_plan { "plan": "<plan text>", "objective": "ship auth v2",
                      "risk_level": "high", "mode": "deep" }
```

## 🤖 Persona Profiles (optional, for orchestration)

Every persona is also installable as a `council-<persona>` Hermes profile
(e.g. `council-skeptic`, `council-arbiter`) so you can run a persona as a full
agent or a Kanban worker — useful when you want a council without external CLIs.
Install with `council install`. Each profile shares your main auth/config
but keeps clean per-persona state. The MCP tools above do NOT require these
profiles; they are an additive orchestration path.

## ⚠️ Pitfalls

- **Do not treat a polished verdict as truth.** `verified` means the council
  parsed/weighed it, not that reality agrees. The falsifier + fastest-check
  fields exist because the council can still be wrong.
- **Do not run `deep` on routine questions** — it's several model calls.
- **Do not pass a huge persona list manually** — use a panel/preset; unbounded
  panels are slow and expensive.
- **A timeout/`error` verdict is a miss, not a `deny`.** Re-issue (identical
  queries are de-duplicated and cached, so a retry is cheap), or fall back to
  your own judgment — never read an error as approval.

## 🧪 Verification

A correct council response is a single JSON object containing a `verdict` (and
for gates, `gate` ∈ allow/conditional/deny) plus a `meta` block naming the
`panel`, `mode`, and `backend_calls`. If you get prose instead of JSON, the call
did not reach the council — check the MCP server is configured and reloaded.
