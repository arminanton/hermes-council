# Hermes integration metadata

Hermes does not auto-scan `COUNCIL_WORKSPACE`. Integration is explicit:

1. Configure MCP to use `$COUNCIL_SRC/bin/hermes-council-server`.
2. Provide `COUNCIL_SRC` and `COUNCIL_WORKSPACE` in the MCP environment.
3. Sync effective skills into your Hermes skills directory (e.g. `<HERMES_HOME>/workspace/skills/council`) only through an explicit operator-approved install/sync step.
4. Sync profile metadata only through an explicit operator-approved step.

This directory is source-side metadata, not a live Hermes plugin directory.
