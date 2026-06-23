#!/usr/bin/env bash
# Hermes Council daemon launcher — durable, re-attachable run owner.
#
# Mirrors the env the stdio council servers run with (from your Hermes
# config.yaml mcp.council.env) so its in-process hermes-lane backend calls
# resolve provider + model + auth identically. Used by the systemd unit and
# for manual starts.
#
# Paths are derived from this script's location, so the project works wherever
# it is cloned. Override any value by exporting it before running.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

export COUNCIL_SRC="${COUNCIL_SRC:-$ROOT/src}"
export COUNCIL_WORKSPACE="${COUNCIL_WORKSPACE:-$ROOT/workspace}"

# Point at your Hermes checkout (the dir containing agent/auxiliary_client.py)
# so the hermes provider lane can import it. If you launch this script with the
# Hermes venv's python on PATH, the lane auto-detects it and this can stay unset.
# export COUNCIL_HERMES_SRC=/path/to/hermes/src

export COUNCIL_PROVIDER="${COUNCIL_PROVIDER:-hermes}"
# export COUNCIL_MODEL=...          # defaults to your configured Hermes model
export COUNCIL_HERMES_TIMEOUT="${COUNCIL_HERMES_TIMEOUT:-180}"
export COUNCIL_MAX_PARALLEL="${COUNCIL_MAX_PARALLEL:-3}"
export PYTHONDONTWRITEBYTECODE=1

# Tunables (defaults are sane; override in the environment if needed):
#   COUNCIL_DAEMON_MAX_JOBS  concurrent jobs (default 4)
#   COUNCIL_RESULT_TTL       cached-verdict reuse window seconds (default 900)
#   COUNCIL_CEILING_FAST/STANDARD/DEEP/DEFAULT  per-mode reaper ceilings

exec "$COUNCIL_SRC/bin/hermes-council-server" --daemon
