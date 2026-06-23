# Changelog

## 1.1.0 — Opt-in anti-sycophancy rigor for gate-class tools

Adds env-controlled rigor knobs to the `gate` and `preflight` tools so an
operator (or an autopilot's terminal gate) can dial up anti-sycophancy strength
for the decisions that matter most, without making routine high-frequency gates
slower or more expensive. Backward compatible: defaults are unchanged.

### Added
- **`COUNCIL_GATE_MODE`** (`fast`/`standard`/`deep`, default `fast`): deliberation
  depth for gate-class calls. `deep` adds the contrarian lens and a second
  Arbiter pass that rechecks agreement bias.
- **`COUNCIL_GATE_PEER_REVIEW`** (`0`/`1`, default `0`): adds the anonymous Borda
  peer-ranking pass to gate-class calls — the structural anti-sycophancy lever.
- **`COUNCIL_GATE_PANEL`** (default unset): run a named panel for gate-class
  calls, e.g. `ship_gate_audited` (security/compliance/pre-mortem/oracle/evidence
  + sycophancy auditor, second pass, accuracy ceiling).
- Recommended strong terminal gate:
  `COUNCIL_GATE_MODE=deep COUNCIL_GATE_PEER_REVIEW=1 COUNCIL_GATE_PANEL=ship_gate_audited`.

### Notes
- Defaults preserve the original behavior exactly (`mode=fast`, no peer review,
  no panel), so existing callers are unaffected.
- A configured `COUNCIL_GATE_PANEL` that the running config has not loaded
  degrades to mode-only rigor instead of raising — the gate stays fail-safe.
- `verdict_only=true` still forces the compact low-latency path and overrides
  the rigor opt-in.
- 8 new tests (`src/tests/test_gate_rigor.py`); full suite 75 passing.

## 1.0.0 — First public release

First public, installable release of this next-generation rebuild on
[arminanton/hermes-council](https://github.com/arminanton/hermes-council). It is
a substantially rewritten and extended derivative of the original
[hermes-council](https://github.com/Ridwannurudeen/hermes-council) (v0.1.1):
same MCP contract, new engine.

### Packaging
- Self-contained project layout (`./src` updatable runtime + `./workspace`
  durable user state); ships with an empty workspace skeleton.
- Portable launchers: `bin/hermes-council-server` uses `env python3`;
  `run-daemon.sh` and the attach helper derive all paths from their own
  location. No machine-specific paths.
- `LICENSE` added (MIT), preserving the original copyright notice.
- Offline pytest suite (67 tests) plus the daemon-control suite run from a fresh
  clone with no provider key.

### Carried forward (from the 0.2.x–0.4.x rebuild line)
- Real persona deliberation engine (no hollow/canned verdicts).
- Hermes-native backend (`COUNCIL_PROVIDER=hermes`) reusing the user's
  configured provider/model/auth; plus codex-cli / copilot-cli / gemini-cli /
  offline lanes and per-persona model lanes.
- Durable, re-attachable run daemon: single-flight dedup, result cache,
  self-recovery reaper, hard wall-clock bounds.
- Curated 24-persona roster, 9 bounded panels (incl. `ship_gate_audited`),
  6 presets.
- Anonymous peer review (Borda), engine-enforced accuracy ceiling, sycophancy
  auditing.
- SSRF-guarded evidence fetch/search with citation-quality scoring.
- stdio + streamable-HTTP + SSE MCP transports and a REST API.
- RL/DPO signals (`CouncilEvaluator`), council-vs-single benchmark harness.
- 24 spawnable `council-*` Hermes profiles + agent defs for Kanban orchestration.

## 0.3.0 — Real persona deliberation

The deliberation engine previously called the model and then discarded its
reasoning, emitting identical hardcoded schema fields ("hollow council"). 0.3.0
makes the council actually deliberate.

### Added
- **Hermes-native backend** (`COUNCIL_PROVIDER=hermes`): stateless chat-completion
  through Hermes' `auxiliary_client`, reusing the user's configured provider+model
  +auth (incl. Copilot/Codex OAuth). Council now runs on the model the user already
  has, with no external CLI. `COUNCIL_HERMES_SRC` / `COUNCIL_HERMES_PROVIDER` /
  `COUNCIL_HERMES_MODEL` / `COUNCIL_HERMES_TIMEOUT`.
- **Structured persona output**: SOUL system prompts + strict JSON contracts;
  robust JSON extraction/coercion; honest degradation (`parse_ok`) instead of
  silent canned output.
- **Engine-enforced accuracy ceiling** from sources/confidence/disagreement/parse
  health (not model self-report).
- **Sycophancy auditor**: deterministic agreement-bias scoring -> confidence cap +
  optional forced Devil's-Advocate pass.
- **Anonymous peer review** (`peer_review=true`): Response A/B/C -> invalid-ballot
  rejection -> Borda aggregate -> fed to the Arbiter.
- **Deep-mode second arbiter pass**.
- **Fault tolerance**: one critic failing degrades and continues; all-failed raises.
- **Curated 24-persona roster + named panels** (`anti_sycophancy`, `architecture`,
  `ship_gate`, `product_strategy`, `research_review`) + **presets** promoted into
  source defaults. `preset=` across engine/MCP/CLI.
- **Council -> Hermes profile generator** (`hermes-council profiles
  list|generate|sync`): `council<name>` profiles with SOUL.md + tags, opt-in sync.
- **Skills**: `council-verify`, `council-review`, `council-gate`; tightened
  `multi-perspective-analysis`.

### Changed
- `standard` stays bounded (`truth`, 3 critics) even with the 24-persona roster.
- Real verdicts (`allow`/`deny`/`conditional`) and per-persona confidence replace
  the constant `conditional` / `0.5x` placeholders.

### Fixed
- Obsolete `DummyProc` test (streaming subprocess interface) — suite was red.
- Source tree cleaned (removed `.bak` cruft; ignore future backups).

## 0.2.0 — INIT-governed bootstrap
- Pristine `COUNCIL_SRC` / durable `COUNCIL_WORKSPACE` split, config bootstrap,
  `.custom` overlay resolver, bounded panel selection, MCP/CLI surfaces, CLI
  provider lanes (codex/copilot/gemini), audit logging.
