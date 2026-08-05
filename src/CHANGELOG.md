# Changelog

## 1.1.1 — Harness-agnostic decoupling + tool-using verification

Council is decoupled from any single host. It runs on its **own venv** (bundles
its own `mcp`, `openai`, and a vendored `pysqlite3` for FTS5/trigram), so it works
under Hermes, the Copilot CLI, Codex, or any orchestrator.

### Added
- **Two/three-pass tool-using verification** (`verifier_agent.py`): personas
  surface what they cannot confirm (falsifiers/assumptions); the engine runs ONE
  unbiased verifier over them — a real tool-using `copilot`/`codex` agent (bounded
  allowlist + hard timeout) or universal web-search on text lanes — then the
  personas re-decide, each seeing findings for **its own** concerns (no
  cross-persona contamination). General across all providers; skipped in `fast`
  mode; `COUNCIL_VERIFIER=0` disables. Knobs: `COUNCIL_VERIFIER_TIMEOUT` /
  `_TOOLS` / `_EFFORT` (default `medium`) / `_CONTEXT`.
- **`council install --target hermes|copilot|both`** with an interactive host
  prompt; `install_into_copilot` writes `council-*.agent.md` for the Copilot CLI.

### Changed
- **Renamed** package `hermes_council` → `council`; binaries
  `hermes-council-server` → `council-server`, `hermes-council` → `council`,
  `hermes-council-attach` → `council-attach` (old names kept as symlinks; a
  `hermes_council` import shim remains for back-compat).
- **Self-contained `hermes` provider lane** — runs on Council's own venv (only
  extra dep is `openai`); auth is still fully inherited from the host's
  `auxiliary_client` (Council never handles auth).
- Default workspace `~/.hermes/council/workspace` → `~/.council/workspace`; legacy
  config path `~/.hermes-council/config.yaml` → `~/.council/config.yaml`.
- Docs and skills de-branded to the harness-neutral name **Council**.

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
- **Council -> Hermes profile generator** (`council profiles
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
