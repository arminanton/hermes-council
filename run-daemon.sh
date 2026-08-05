#!/usr/bin/env bash
# Council daemon launcher — durable, re-attachable run owner.
# Mirrors the exact env the stdio council servers run with (from config.yaml
# mcp.council.env) so its in-process hermes-lane backend calls resolve provider
# + model + auth identically. Used by the systemd unit and for manual starts.
set -euo pipefail

export COUNCIL_SRC=/mnt/devvm/custom/hermes/council/src
export COUNCIL_WORKSPACE=/mnt/devvm/custom/hermes/council/workspace
export COUNCIL_HERMES_SRC=/mnt/devvm/custom/hermes/src
export COUNCIL_PROVIDER=hermes
export COPILOT_GH_USER=e126380_magh
export COUNCIL_MODEL=claude-opus-4.7
export COUNCIL_HERMES_TIMEOUT=180
export COUNCIL_MAX_PARALLEL=3
# Anti-sycophancy rigor for the terminal gate/preflight tools (opt-in).
export COUNCIL_GATE_MODE=deep
export COUNCIL_GATE_PEER_REVIEW=1
export COUNCIL_GATE_PANEL=ship_gate_audited
export PYTHONPYCACHEPREFIX=/mnt/devvm/custom/tmp/council-pycache
export HOME=/home/ndsadmin
export PATH=/mnt/devvm/custom/hermes/src/venv/bin:/home/ndsadmin/.local/bin:/usr/local/bin:/usr/bin:/bin

# Tunables (defaults are sane; override in the environment if needed):
#   COUNCIL_DAEMON_MAX_JOBS  concurrent jobs (default 4)
#   COUNCIL_RESULT_TTL       cached-verdict reuse window seconds (default 900)
#   COUNCIL_CEILING_FAST/STANDARD/DEEP/DEFAULT  per-mode reaper ceilings

exec /mnt/devvm/custom/hermes/council/src/bin/council-server --daemon
