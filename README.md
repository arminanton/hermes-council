<div align="center">

# Council

**Durable, adversarial preflight and decision review for autonomous agents.**

Council gives an autonomous agent a dedicated judgment layer. Before it
ships a plan, changes code, accepts a claim, or runs a risky command, it can
convene a council of independent critic personas that argue, dissent, and then
synthesize a calibrated, structured verdict — not another long chain-of-thought.

It is **harness-agnostic**: it runs as an MCP server (stdio / HTTP / SSE) or a
REST API, so any host — Hermes Agent, the Copilot CLI, Codex, or your own
orchestrator — can call it. This is a **next-generation rebuild** of the original
[hermes-council](https://github.com/Ridwannurudeen/hermes-council): same MCP
contract, but with a durable run daemon, a 24-persona roster, bounded panels and
presets, anonymous peer review, an engine-enforced accuracy ceiling, multi-lane
providers, and 24 spawnable persona profiles for Kanban orchestration.

</div>

---

## 💡 Why It Exists

Autonomous agents fail not on syntax but on judgment: an overconfident plan, a
weak claim accepted because it sounded authoritative, an unsafe command, a diff
that looks plausible but breaks a boundary. A single model reviewing its own
work tends to agree with itself. The Council forces **structured disagreement**
— multiple lenses that are explicitly told *not* to balance — and a separate
Arbiter that reads their raw outputs as data and refuses to treat user
preference as truth.

## 🚀 What Makes This Version Different

| Capability | Original | Council (this fork) |
|---|---|---|
| Personas | 5 | **24** (5 core + 18 anti-sycophancy lenses + sycophancy auditor) |
| Bounded panels | — | **9** (truth, anti_sycophancy, architecture, ship_gate(+audited), product_strategy, research_review, fast, deep) |
| Presets | — | **6** (balanced, security, arch, product, research, adversarial) |
| Anonymous peer review | — | **Yes** — Borda aggregate + disagreement map |
| Accuracy ceiling | — | **Engine-enforced** (caps confidence when evidence is thin or critics disagree) |
| Tool-using verification | — | **Two/three-pass** — personas surface what they can't confirm, ONE unbiased verifier agent checks it with real tools (or web search), personas re-decide on the findings |
| Sycophancy audit | — | **Yes** — scores agreement bias, can force a Devil's-Advocate re-deliberation |
| Provider lanes | OpenRouter/OpenAI | **hermes / in-process (host-native), codex-cli, copilot-cli, gemini-cli, offline** |
| Durability | call dies with the connection | **Daemon owns the run** — re-attach, single-flight dedup, self-recovery reaper |
| Wall-clock safety | read-timeout only | **Hard wall-clock bound** per backend call (kills dripping-stream hangs) |
| Persona orchestration | — | **24 spawnable `council-*` Hermes profiles** + agent defs for Kanban |
| RL / DPO signals | DPO pairs + rewards | **Yes** — `CouncilEvaluator`, normalized rewards, DPO pairs from peer-ranking |
| Evidence retrieval | URL fetch + search | **Yes** — SSRF-guarded fetch + search, **plus citation-quality scoring** that relaxes the ceiling |
| Transport | stdio | **stdio + streamable-HTTP + SSE MCP + a REST API** |
| Low-latency gate | — | **`verdict_only`** compact mode |
| Benchmarks | roadmap | **Council-vs-single-model harness + planted-flaw dataset** |
| Tool names | `mcp_council_council_*` | **`mcp_council_*`** (clean) + legacy aliases |
| Layout | pip package | **`./src` (updatable) + `./workspace` (durable user state)** |

It keeps everything the original shipped at the MCP surface (the same 8 tools,
`fast/standard/deep` modes, structured verdicts, custom personas, audit logs,
packaged skills, stdio transport) and extends it.

## ✨ Headline Features

- 🛫 **Preflight risky actions** — review deploys, migrations, file ops, public
  messages before execution. Returns a verdict, blocking risks, required checks,
  and a safer alternative.
- 🔍 **Review plans and diffs** — stress-test implementation plans and code diffs
  for bugs, missing tests, integration failures, security regressions, weak
  assumptions.
- ✅ **Stress-test claims and decisions** — fact-check a claim or compare options
  against explicit criteria and get one recommended path with risks and gaps.
- 🎭 **Adversarial deliberation** — 24 lenses across curated panels expose
  disagreement; the Arbiter synthesizes a calibrated verdict.
- 🗳️ **Anonymous peer review** — personas rank each other's anonymized outputs
  (Borda); the Arbiter receives the aggregate ranking and a disagreement map.
- ♻️ **Durable & re-attachable** — runs are owned by a long-lived daemon, so a
  dropped connection never orphans work; an identical re-issue re-attaches or
  reuses the cached verdict instead of recomputing.
- 🧩 **Persona profiles** — every persona is also a spawnable `council-*` Hermes
  profile + agent definition for Kanban / task orchestration.

## 🏛️ Architecture

```text
Hermes Agent
    │  MCP stdio / HTTP / SSE tool call (mcp_council_*)
    ▼
council server (stdio adapter)
    │  submit + poll (re-attachable by content hash)
    ▼
council daemon  ◄── systemd / auto-start ──► durable result cache
    │
    ├─ single-flight dedup        (identical queries share one run)
    ├─ self-recovery reaper       (per-mode wall-clock ceilings)
    └─ run_council()
         ├─ parallel deliberators (panel-selected lenses, one lens each)
         │     each call is wall-clock bounded (no dripping-stream hangs)
         ├─ optional sycophancy audit → may force a Devil's-Advocate pass
         ├─ optional anonymous peer review (Borda ranking + disagreement)
         └─ Arbiter
               ├─ separates user-want vs evidence vs safest path vs likely-wrong
               ├─ applies the accuracy ceiling
               └─ emits the structured JSON verdict
```

If the daemon is unreachable the adapter transparently falls back to in-process
deliberation, so the council never goes dark.

### Call flow

```mermaid
sequenceDiagram
    autonumber
    participant Client
    participant Adapter
    participant Daemon
    participant Cache
    participant Worker
    participant LLM
    Note over Client,LLM: Adapter = MCP stdio/http/sse or REST /v1 · Worker = run_council() · LLM = model lane(s)
    Client->>Adapter: tool call (query / gate / ...)
    Adapter->>Adapter: normalize name + hash args
    Adapter->>Daemon: submit(tool, args)
    Daemon->>Cache: lookup by content hash
    alt cached verdict (fresh)
        Cache-->>Daemon: result
        Daemon-->>Adapter: cached (instant)
    else identical run in flight
        Daemon-->>Adapter: re-attach to running job
    else new run
        Daemon->>Worker: dispatch (bounded worker pool)
        opt evidence_search
            Worker->>Worker: SSRF-guarded fetch + citation scoring
        end
        Worker->>LLM: deliberators (parallel, per-persona lanes)
        LLM-->>Worker: critiques
        opt peer_review
            Worker->>LLM: anonymous Borda ranking
            LLM-->>Worker: ballots
        end
        Worker->>LLM: arbiter synthesis + accuracy ceiling
        LLM-->>Worker: structured verdict
        Worker-->>Cache: persist result
        Worker-->>Daemon: result
        Daemon-->>Adapter: result
    end
    Adapter-->>Client: JSON verdict
    Note over Daemon,Worker: self-recovery reaper bounds any stuck run by per-mode ceiling
    Note over Adapter,Daemon: daemon unreachable means the adapter runs in-process (never goes dark)
```

The REST API (`/v1/council/{tool}`) and the MCP transports share this exact
path — see [`examples/api_usage.md`](examples/api_usage.md) and
[`openapi.yaml`](openapi.yaml).

## ⚡ Quickstart

This build ships as a self-contained project, not a pip package — `./src` holds
the updatable runtime, `./workspace` holds durable user state that survives
updates.

### 1. Point Hermes at the council MCP server

Add to `~/.hermes/config.yaml`:

```yaml
mcp_servers:
  council:
    command: /path/to/council/src/bin/council-server
    env:
      COUNCIL_SRC: /path/to/council/src
      COUNCIL_WORKSPACE: /path/to/council/workspace
      COUNCIL_PROVIDER: hermes          # reuse your configured Hermes model
      COUNCIL_HERMES_TIMEOUT: "180"     # per-call wall-clock bound (seconds)
      COUNCIL_MAX_PARALLEL: "3"
```

`COUNCIL_PROVIDER=hermes` reuses whatever model/provider/auth Hermes already has
(Copilot, Codex, OpenRouter, direct keys). To use an external CLI lane instead,
set `COUNCIL_PROVIDER` to `codex-cli`, `copilot-cli`, or `gemini-cli`.

Then restart Hermes Agent or run `/reload-mcp`. Tools appear with clean names —
`mcp_council_query`, `mcp_council_gate`, and so on (the legacy
`mcp_council_council_*` aliases remain available for back-compat; set
`COUNCIL_LEGACY_TOOL_NAMES=0` to hide them once nothing depends on them).

### 2. (Optional) Run the durable daemon

The adapter auto-starts the daemon on first use, but for always-warm,
self-healing operation run it under a supervisor:

```bash
# one-off
council/run-daemon.sh

# or as a systemd user service (Restart=always)
systemctl --user enable --now council-daemon.service

# status
council/src/bin/council-server --daemon-status
```

### 3. (Optional) Install the persona agents into a host

```bash
# Choose a host interactively (Hermes / Copilot CLI / both):
council install                          # prompts for the target; --dry-run to preview

# …or name it non-interactively:
council install --target hermes          # ~/.hermes: agent defs + spawnable profiles
council install --target copilot         # ~/.copilot: council-*.agent.md agent defs
council install --target both
council install --target hermes --provider copilot --model claude-opus-4.7   # pin a lane (hermes)
```

Into **Hermes** this creates `council-*` profiles (e.g. `council-skeptic`,
`council-arbiter`) that share your main auth/config but keep clean per-persona
state, plus agent definitions under `<HERMES_HOME>/agents/`. Into the **Copilot
CLI** it writes `council-*.agent.md` agent defs under `<COPILOT_HOME>/agents/`
(Copilot has no profile/Kanban concept, so agent defs are the whole surface).
They are
optional — the MCP tools work without them.

### 4. (Optional) Install the usage skills

The packaged skills (including `using-council`, which teaches an agent how
to drive every tool/mode/panel) live under `src/defaults/skills/council/`. Sync
them into your Hermes skills directory through your normal skill-install step.

## 🧰 Tools

Tool names are short; under the `council` server they surface in Hermes as
`mcp_council_query` etc. (legacy `council_*` aliases also work).

| Tool | Purpose | Best use |
|------|---------|----------|
| 🧠 `query` | General adversarial deliberation | Complex questions with no obvious answer |
| 🚦 `gate` | Fast safety decision | `allow` / `conditional` / `deny` before an action |
| 🛫 `preflight` | Gate with explicit checks | Deploy, migration, irreversible command |
| 📋 `review_plan` | Plan review | Implementation plan before coding |
| 🔬 `review_diff` | Diff review | Code changes before commit or PR |
| ✅ `review_claim` | Claim review | Fact-check / stress-test a statement |
| ⚖️ `decision` | Option comparison | Pick one path from several |
| 📐 `evaluate` | Content quality critique | Specs, research, generated answers |

`query` and `gate` also accept `verdict_only=true` → a compact
`{verdict, confidence, required_checks, safe_alternative, ...}` (no raw
deliberations) for low-latency gating. `query` accepts `evidence_search=true`
(+ optional `evidence_urls`) to fetch and cite verified sources.

### Modes

| Mode | Deliberators | Use |
|------|-------------|-----|
| `fast` | 1 critic + Arbiter | Cheap pre-checks and gates |
| `standard` | 3 critics + Arbiter | Default review |
| `deep` | 4 critics + second Arbiter pass | High-stakes or contentious decisions |

### Panels and presets

Pass `panel=` for a curated lens set, or `preset=` for a friendly alias:

- `truth` (`balanced`) · `anti_sycophancy` (`adversarial`) · `architecture`
  (`arch`) · `ship_gate` / `ship_gate_audited` (`security`) · `product_strategy`
  (`product`) · `research_review` (`research`)

Panels keep runs **bounded** — `standard` council never accidentally invokes all
24 personas. For a hard decision, add `peer_review=true`.

## 📤 Output Contract

Every deliberator returns a single JSON object:

```jsonc
{
  "claim": "...",                 "confidence": 0.0,
  "evidence": [],                 "assumptions": [],
  "falsifier": "...",             "user_agreement_risk": "...",
  "best_counterargument": "...",  "key_points": [],  "sources": []
}
```

The Arbiter returns the synthesis, which **separates** the questions a single
model usually blurs together:

```jsonc
{
  "what_user_seems_to_want": "...",
  "what_evidence_supports": "...",
  "safest_reversible_path": "...",
  "most_likely_wrong_point": "...",
  "fastest_uncertainty_reducing_check": "...",
  "accuracy_ceiling_applied": true,
  "accuracy_ceiling_reason": "no critic attached verifiable sources",
  "verdict": "conditional",
  "required_checks": ["..."],
  "safe_alternative": "..."
}
```

The **accuracy ceiling** is engine-enforced, not model self-reported: confidence
is capped when no sources are attached, mean critic confidence is low, critics
disagree sharply, or any pass returned unparseable output. A polished but
unsupported answer cannot earn a high score.

## 🔎 Tool-using verification (two/three-pass)

Council personas are **text reasoners** — they can argue, but they cannot open a
file, run a command, or fetch a URL to *check* a claim. So a persona can only say
"this is unverified," never go and verify it. Council closes that gap with a
bounded, engine-run verification pass:

1. **Pass 1 — deliberate.** The personas run and each surfaces what it cannot
   confirm (its `falsifier` + load-bearing `assumptions`).
2. **Verify.** The engine aggregates those open items into one brief and runs a
   **single, unbiased verifier** over them — checked once, not re-checked by
   every persona. The verifier adapts to the provider:
   - `copilot` / `codex` → a **real tool-using agent** (`-p` with a *bounded*
     tool allowlist: read files, run read-only shell, fetch URLs), hard-timeout
     fenced so it can never wander into a multi-thousand-second hang.
   - `hermes` / any text provider → **universal web-search verification** of the
     open items (SSRF-guarded; works with zero host tooling).
3. **Pass 2 — re-decide.** The personas run again with the verifier's findings as
   first-class evidence. Each persona sees the findings for **its own** concerns
   first, so one lens's need never contaminates another's (personas are drafted
   to seek *different* perspectives — the verifier serves each without cross-talk).

The findings are surfaced in the result (`result["verification"]` with
`strategy`, `brief`, and per-finding `status`/`detail`/`personas`) and relax the
accuracy ceiling exactly like a verified citation. Verification is a **general
capability** across every provider and every entry point (MCP tool call,
autopilot auto-review), gated by cost: it is skipped in `fast` mode and can be
disabled with `COUNCIL_VERIFIER=0`.

## 🎭 The Personas

**24 critics, each holding exactly one lens.** The same model wears every persona
through an isolated, stateless call, so diversity comes from *role + lens + the
deliberation contract*, not from juggling providers. Every critic is told **not
to balance** (balancing is the Arbiter's job), so nobody softens their finding to
sound reasonable. A curated **panel** decides which lenses fire for a given
question; the `standard` council never wakes all 24 at once.

### ⭐ The Core Five

The original council. Present in the default `truth`/`deep` panels.

| | Persona | The one job it holds |
|:--:|---|---|
| 📣 | **Advocate** | Steelman the proposal, argue its strongest *useful* case and name the assumptions it rests on. Never strawmans the opposition. |
| 🔍 | **Skeptic** | Hunt falsifiers, hidden assumptions, weak or missing evidence, and user-agreement risk. Assumes the confident answer hides a gap until proven otherwise. |
| 🔮 | **Oracle** | Ground everything in evidence quality, base rates, and uncertainty. Names what is known, what is unknown, and the single check that most reduces doubt. |
| ♟️ | **Contrarian** | Argue the neglected, unpopular, non-obvious path the group is most likely to dismiss. |
| ⚖️ | **Arbiter** | Synthesize the critics into one verdict *without* treating user preference as truth. Separates what the user wants from what the evidence supports. |

### 🛡️ The 18 specialist lenses

The anti-sycophancy roster. Each is a domain expert with a single sharp question.

<details>
<summary><b>🔬 Truth &amp; assumptions</b> — 4 lenses that attack the reasoning itself</summary>

<br/>

| | Lens | What it catches |
|:--:|---|---|
| 📑 | **Evidence Auditor** | Factual support, citations, base rates, source quality. Distrusts any assertion not backed by a verifiable artifact, and says so. |
| 🕵️ | **Assumption Hunter** | The hidden, load-bearing assumptions. States exactly what must be true for the claim to hold. |
| ⏳ | **Pre-mortem Analyst** | Assumes the plan already failed six months out and explains why, mechanism by mechanism, ranked by likelihood × blast radius. |
| 😈 | **Devil's Advocate** | Argues the strongest contrary case from a hostile-but-informed position, even when the conclusion sounds reasonable. Disagrees productively. |

</details>

<details>
<summary><b>🏗️ Engineering &amp; architecture</b> — 5 lenses that pressure-test the build</summary>

<br/>

| | Lens | What it catches |
|:--:|---|---|
| 🔐 | **Security Auditor** | Security, privacy, abuse, auth, secret-handling, data exposure. Applies STRIDE/MITRE thinking and assumes an adversary is reading. |
| ✂️ | **Simplicity Champion** | Overengineering, unnecessary complexity, premature abstraction, YAGNI violations. Proposes the simplest viable alternative. |
| 📈 | **Scalability Architect** | Whether the approach survives 10× growth in users, data, traffic, or team, and names the first bottleneck to break. |
| 🔧 | **Maintainability Advocate** | Whether a future engineer can understand, test, debug, and safely modify this. Flags knowledge silos and irreversible coupling. |
| 🧰 | **DX Critic** | Developer ergonomics, error messages, debugging surface, observability, ease of local reproduction. |

</details>

<details>
<summary><b>💰 Cost, delivery &amp; compliance</b> — 3 lenses that keep it shippable and legal</summary>

<br/>

| | Lens | What it catches |
|:--:|---|---|
| 🦅 | **Budget Hawk** | Cost, time, operational burden, opportunity cost. Quantifies where possible; flags scope inflation and hidden recurring costs. |
| 🗂️ | **Chief of Staff** | Converts debate into actionable decision logic and sequencing. Names the next reversible step and strips the theatrics. |
| 📜 | **Compliance Officer** | Regulatory, contractual, audit, license, and process constraints. Flags anything that violates declared policy or creates legal exposure. |

</details>

<details>
<summary><b>🎨 Product, users &amp; research</b> — 6 lenses that check it helps a real human</summary>

<br/>

| | Lens | What it catches |
|:--:|---|---|
| 🙋 | **User Advocate** | Whether the proposal helps the user's *real* goal, not just the literal request. Surfaces unstated needs. |
| 🖼️ | **Design Critic** | Usability, UX coherence, visual hierarchy, accessibility, communication quality. |
| 📊 | **Business Strategist** | Strategy alignment, value capture, revenue impact, positioning, competitive surface. |
| 💡 | **Innovation Explorer** | Non-obvious alternatives, relevant recent art the author may not know, emerging approaches that reframe the problem. |
| 🧪 | **Methodologist** | Research and evaluation methodology, experimental design, statistical reasoning, reproducibility. |
| 📝 | **Harsh Referee** | The hostile peer reviewer who is not paid to be nice. Rejects unless the work is actually new, correct, and significant. |

</details>

### 🪞 The meta-lens: Sycophancy Auditor

One persona does not judge the *proposal*, it judges the **panel**. The Sycophancy
Auditor inspects the other critics for agreement bias: tone-matching, an absent
counterargument, a missing falsifier, confidence inflation. When the council is
just telling the user what they want to hear, it **forces a Devil's-Advocate
re-deliberation** and demands the confidence be lowered before synthesis. It is
the reason a friendly panel cannot quietly rubber-stamp a bad idea.

### 🧩 Which lenses each panel fires

A panel is a bounded bundle of lenses plus the Arbiter. Pass `panel=` (or the
friendly `preset=` alias). Every panel below also runs the **Arbiter**; a ✅ in
*2nd pass* means a second Arbiter synthesis re-checks the panel for agreement bias.

| Panel (`preset`) | Lenses it convenes | 2nd pass |
|---|---|:--:|
| 🎯 `truth` (`balanced`) | Skeptic · Oracle · Advocate | — |
| ⚡ `fast` | Skeptic | — |
| 🌊 `deep` | Skeptic · Oracle · Advocate · Contrarian | ✅ |
| 🥊 `anti_sycophancy` (`adversarial`) | Skeptic · Devil's Advocate · Assumption Hunter · Evidence Auditor · Pre-mortem Analyst · Sycophancy Auditor | ✅ |
| 🏛️ `architecture` (`arch`) | Security Auditor · Simplicity Champion · Scalability Architect · Maintainability Advocate · DX Critic | — |
| 🚢 `ship_gate` (`security`) | Security Auditor · Compliance Officer · Pre-mortem Analyst · Oracle · Sycophancy Auditor | ✅ |
| 📦 `product_strategy` (`product`) | Business Strategist · User Advocate · Design Critic · Innovation Explorer · Budget Hawk | — |
| 🔬 `research_review` (`research`) | Methodologist · Harsh Referee · Evidence Auditor · Assumption Hunter · Oracle | ✅ |

> 🔒 `ship_gate_audited` is the ninth panel: `ship_gate` plus the **Evidence
> Auditor**, auto-selected for the strictest gate-class calls
> (`COUNCIL_GATE_PANEL=ship_gate_audited`).

> 🛠️ **Make them yours.** Add or override any persona in
> `workspace/personas/persona-roster.yaml` and any panel in
> `workspace/panels/panels.yaml`. Workspace overrides never touch `./src`, so an
> update never clobbers your roster.

## ⚙️ Configuration

Set in the MCP server `env` block (or the environment). Sensible defaults ship
out of the box, so this whole table is optional.

<details>
<summary><b>📋 Full environment-variable reference</b> (click to expand)</summary>

<br/>

| Variable | Description | Default |
|---|---|---|
| `COUNCIL_PROVIDER` | Backend lane: `hermes`, `codex-cli`, `copilot-cli`, `gemini-cli`, `offline` | `offline` |
| `COUNCIL_MODEL` | Model for persona calls | provider default |
| `COUNCIL_HERMES_TIMEOUT` | Per-call wall-clock bound (s) for the `hermes` lane | `150` |
| `COUNCIL_MAX_PARALLEL` | Max parallel deliberators | `3` |
| `COUNCIL_SRC` | Path to the updatable source tree | auto |
| `COUNCIL_WORKSPACE` | Path to durable user state | `<src>/../workspace` |
| `COUNCIL_DAEMON` | `0` disables daemon delegation (always in-process) | `1` |
| `COUNCIL_DAEMON_MAX_JOBS` | Daemon worker concurrency | `4` |
| `COUNCIL_RESULT_TTL` | Cached-verdict reuse window (s) | `900` |
| `COUNCIL_CEILING_FAST` / `_STANDARD` / `_DEEP` | Reaper wall-clock ceilings (s) | `420` / `900` / `1500` |
| `COUNCIL_ARBITER_MODEL` / `COUNCIL_DELIBERATOR_MODEL` | Per-role model lane override | run default |
| `COUNCIL_MODEL_<PERSONA>` | Per-persona model lane (e.g. `COUNCIL_MODEL_SKEPTIC`) | per-role/default |
| `COUNCIL_EVIDENCE_SEARCH` | Enable DuckDuckGo evidence search | `0` |
| `COUNCIL_VERIFIER` | Enable the two/three-pass tool-using verification (skipped in `fast` mode regardless) | `1` |
| `COUNCIL_VERIFIER_TIMEOUT` | Hard wall-clock bound (s) for the verifier agent | `180` |
| `COUNCIL_VERIFIER_TOOLS` | Bounded tool allowlist for the copilot/codex verifier | `shell,read,fetch` |
| `COUNCIL_VERIFIER_EFFORT` | Reasoning effort for the verifier agent (falls back to `COUNCIL_REASONING_EFFORT`) | `medium` |
| `COUNCIL_VERIFIER_CONTEXT` | Verifier context window tier (`long`/`long_context` for large reads) | CLI default |
| `COUNCIL_GATE_MODE` | Rigor of `gate`/`preflight` deliberation: `fast`/`standard`/`deep` | `fast` |
| `COUNCIL_GATE_PEER_REVIEW` | Add anonymous peer review to gate-class calls | `0` |
| `COUNCIL_GATE_PANEL` | Named panel for gate-class calls (e.g. `ship_gate_audited`) | unset |
| `COUNCIL_LEGACY_TOOL_NAMES` | Expose `council_*` tool aliases | `1` |
| `COUNCIL_HTTP_HOST` / `COUNCIL_HTTP_PORT` | Bind for `--http`/`--sse`/`--api` | `127.0.0.1` / `8848` |
| `COUNCIL_API_TOKEN` | Bearer token for the REST API | unset (open on loopback) |

</details>

### Per-persona model lanes

Run different personas on different models — e.g. a strong Arbiter over cheap
critics, or a code-specialized model for the security lens:

```bash
COUNCIL_ARBITER_MODEL=claude-opus-4.7 \
COUNCIL_DELIBERATOR_MODEL=claude-haiku-4.5 \
COUNCIL_MODEL_SECURITYAUDITOR=gpt-5.3-codex \
  council-server
```

Resolution order per persona: roster `provider`/`model` field → `COUNCIL_*_<PERSONA>`
→ `COUNCIL_ARBITER_*` / `COUNCIL_DELIBERATOR_*` → run default. Each result's
`meta.lanes` / `meta.distinct_models` report exactly what every persona used.

The daemon is what makes this build safe for many agents to share:

- **Re-attach** — a run is keyed by a content hash and owned by the daemon. If
  the agent's connection drops mid-call, the work keeps running; the re-issue
  re-attaches to the same run or its cached result.
- **Single-flight** — identical concurrent queries collapse to one computation,
  so five agents asking the same thing don't fan out into five full panels.
- **Self-recovery reaper** — a run that exceeds its per-mode ceiling is turned
  into a cached error instead of an unbounded hang; nothing needs killing.
- **Wall-clock bound** — each backend call is abandoned past a hard deadline,
  defeating the dripping-stream/read-timeout class of multi-thousand-second hang.

Inspect live runs anytime: `council-server --daemon-status`.

## 🧠 RL / Evaluator, Evidence, and Transports

**RL / DPO signals.** Use the Council as a reward + preference source:

```python
from council.rl import CouncilEvaluator
ev = CouncilEvaluator(mode="standard", peer_review=True)
v = ev.evaluate(content="Ship after tests pass.", question="Safe to deploy?", criteria=["safety", "rollback"])
reward = ev.normalized_reward(v)     # float in [-1, 1], damped by the accuracy ceiling
pairs  = ev.dpo_pairs(v.raw)         # [{prompt, chosen, rejected, margin}] from peer ranking
```

**Evidence + citations (SSRF-guarded).** Set `evidence_search=true` (and/or pass
`evidence_urls`). The engine fetches public URLs only — loopback, private,
link-local, CGNAT, and cloud-metadata IPs are blocked *before* any request and
re-checked on every redirect — strips them to snippets, and scores citation
quality. Results separate `verified_sources` (we fetched) from model `sources`,
and high-quality citations relax the accuracy ceiling. Web search is off by
default (`COUNCIL_EVIDENCE_SEARCH=1` to enable).

**Transports.** Beyond stdio MCP:

```bash
council-server --http   # streamable-HTTP MCP   (COUNCIL_HTTP_HOST/PORT)
council-server --sse    # SSE MCP
council-server --api    # plain REST: POST /v1/council/{tool}, GET /v1/health|daemon/status|runs
```

The REST API delegates to the same durable daemon and supports an optional
`COUNCIL_API_TOKEN` bearer. Bind loopback + reverse-proxy for remote exposure.

**Audit & calibration.** `council audit list|show <key>` inspects any past
verdict from the durable cache; `council stats` reports verdict mix,
mean confidence, and accuracy-ceiling rate. `council smoke` runs a live
gate+query through the configured lane.

**Benchmarks.** `python -m council.benchmarks.run_benchmark --live`
compares Council vs single-model critique on a planted-flaw dataset. Two sets
ship: an obvious-flaw set and a `subtle_dataset.json` of plausible-but-wrong
claims; `--neutral-single` gives the single-model baseline a plain prompt
("just ask your model"), `--offline` validates the harness deterministically.

*Illustrative run (claude-haiku-4.5, standard mode):* on both the obvious set
(adversarial single prompt) and the subtle set (neutral single prompt),
single-model and Council both caught **100%** of flaws — a strong modern model
already surfaces these when asked. The Council's **measurable edge is
calibration and structure**: it returns confidence matched to severity (e.g.
0.12 for an unsupported claim via the accuracy ceiling; 0.44 for a debatable
caching call; 0.95 for clear violations) plus machine-actionable
`deny`/`conditional` verdicts with `required_checks` and a `safe_alternative` —
where a single model returns undifferentiated prose. The catch-rate gap widens
with weaker models, subtler adversarial traps, and when a consumer needs a
structured verdict rather than an essay. (We report parity honestly rather than
manufacture a gap — that is the council's whole point.)

## 🧭 Honest Limitations

- `verified`/parsed does not mean *true* — the Arbiter still weighs evidence, and
  the falsifier + fastest-check fields exist because the council can be wrong.
- Citation-quality scoring is a heuristic (reachability + relevance + authority +
  specificity); it ranks credibility, it does not prove correctness.
- The council adds latency and token cost; use `fast`/`gate`/`verdict_only` for
  routine checks.
- JSON-field compliance depends on the model; fallback text parsing is built in.
- DuckDuckGo HTML search can change; supplied URLs are more reliable than search.
- Offline benchmark numbers only validate the harness — real catch-rate
  comparisons require `--live` with a provider key.

### Roadmap

- Source recency/date extraction for citation scoring.
- Live-provider CI smoke gated on a secret.
- Published benchmark results across providers and model tiers.

## 🗂️ Project Layout

```mermaid
graph TD
    ROOT["council/"] --> SRC["src/ — updatable runtime (ships releases)"]
    ROOT --> WS["workspace/ — durable user state (survives updates)"]
    ROOT --> EX["examples/ — usage + integration guides"]
    ROOT --> API_SPEC["openapi.yaml — REST API spec"]
    ROOT --> DOCS["README · HANDLER · INIT · run-daemon.sh"]

    SRC --> BIN["bin/council-server"]
    SRC --> LIB["libs/council/"]
    SRC --> DEF["defaults/ — personas · panels · profiles · skills"]
    SRC --> TST["tests/ + benchmarks dataset"]

    LIB --> CORE["server.py · deliberation.py · client.py · runstore.py"]
    LIB --> DUR["daemon.py · daemon_client.py — durability"]
    LIB --> FEAT["evidence.py · peer_review.py · sycophancy.py · profiles.py"]
    LIB --> IFACE["api.py · cli.py · audit.py"]
    LIB --> RL["rl/ — CouncilEvaluator (rewards + DPO)"]
    LIB --> BENCH["benchmarks/ — matrix + council-vs-single harness"]

    WS --> WSD["personas/ · panels/ · config/ · audit/ · runs/ · state/"]
    EX --> EXD["integrations · api_usage · benchmark_matrix · plan/diff/gate"]
```

Annotated tree:

```text
council/
  src/                      # updatable runtime (ships releases)
    bin/council-server
    libs/council/
      server.py             # MCP adapter (stdio/http/sse) — delegates to daemon
      daemon.py             # durable run owner (unix socket, reaper, dedup)
      daemon_client.py      # adapter↔daemon client + auto-start
      runstore.py           # content-hash store, cache, cancel, ceilings
      deliberation.py       # panels/modes orchestration + Arbiter + evidence wiring
      peer_review.py        # anonymous Borda peer ranking
      personas.py           # roster/panel/preset resolution
      profiles.py           # council-* profile + agent-def installer
      client.py             # provider lanes + wall-clock bound
      evidence.py           # SSRF-guarded fetch/search + citation scoring
      api.py                # REST API (starlette/uvicorn) + OpenAPI serving
      audit.py              # run-cache inspection + calibration stats
      cli.py                # council CLI (install/audit/stats/smoke/…)
      rl/evaluator.py       # CouncilEvaluator: rewards + DPO pairs
      benchmarks/           # feature_matrix + council-vs-single harness + datasets
      prompts.py / parsing.py / schemas.py / sycophancy.py / resources.py
    defaults/
      personas/persona-roster.yaml   panels/panels.yaml   profiles/index.yaml
      skills/council/                # packaged skills (incl. using-council)
    tests/                  # offline pytest suite (230) + daemon control suite
  workspace/                # durable user state (survives updates)
    personas/  panels/  config/  audit/  runs/  state/
  examples/                 # integrations.md · api_usage.md · benchmark_matrix.md
                            #   plan_review.md · diff_review.md · gate_and_evidence.md
  openapi.yaml              # REST API spec (served at /openapi.json)
  run-daemon.sh             # daemon launcher
  README.md  HANDLER.md  INIT.md
```

## 🧪 Verification

```bash
# offline, deterministic — no network, no provider key
COUNCIL_SRC=$PWD/src COUNCIL_WORKSPACE=$PWD/workspace PYTHONPATH=$PWD/src/libs \
  python -m pytest src/tests/ -q
python src/tests/test_daemon_control.py    # daemon: dedup, cache, cancel, reaper, fallback

# smoke a real verdict (uses your configured lane)
src/bin/council-server --call-tool gate \
  --args-json '{"action":"deploy","risk_level":"low"}'
```

## 📚 Documentation & Examples

- [`examples/integrations.md`](examples/integrations.md) — register the MCP in
  Claude Desktop/Code, GitHub Copilot, VS Code, Cursor, Gemini CLI, Codex CLI,
  Antigravity (agy), Zed, IntelliJ/JetBrains, and over HTTP/SSE.
- [`examples/api_usage.md`](examples/api_usage.md) + [`openapi.yaml`](openapi.yaml)
  (served at `/openapi.json` and `/openapi.yaml`) — REST API: curl, Python,
  in-process, and HTTP/SSE MCP.
- [`examples/benchmark_matrix.md`](examples/benchmark_matrix.md) — measured
  capability + latency matrix across every mode/panel/preset/feature.
- [`examples/plan_review.md`](examples/plan_review.md),
  [`diff_review.md`](examples/diff_review.md),
  [`gate_and_evidence.md`](examples/gate_and_evidence.md) — task-shaped walkthroughs.

Regenerate the matrix anytime:
`python -m council.benchmarks.feature_matrix --live --markdown`.

## 🙏 Credits

Built on the adversarial-council concept from
[NousResearch/hermes-agent #848](https://github.com/NousResearch/hermes-agent/pull/848)
and the original [Ridwannurudeen/hermes-council](https://github.com/Ridwannurudeen/hermes-council).
This fork adds the durability daemon, expanded roster/panels, peer review,
accuracy ceiling, multi-lane providers, and persona profiles.

## 📄 License

MIT.
