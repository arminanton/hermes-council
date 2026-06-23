# Registering Hermes Council as an MCP server

Hermes Council is a standard **stdio MCP server** (and optionally **HTTP/SSE**),
so any MCP-capable client can use it. Everything below registers the same
server; only the config format differs per client.

## The command

```text
command:  /ABS/PATH/council/src/bin/hermes-council-server
env:
  COUNCIL_SRC:        /ABS/PATH/council/src
  COUNCIL_WORKSPACE:  /ABS/PATH/council/workspace
  COUNCIL_PROVIDER:   hermes          # or: copilot-cli | codex-cli | gemini-cli | offline
  COUNCIL_MODEL:      claude-opus-4.7 # backend model for persona calls
  COUNCIL_HERMES_TIMEOUT: "180"
```

Tools then appear (depending on the client's prefixing) as `query`, `gate`,
`preflight`, `review_plan`, `review_diff`, `review_claim`, `decision`,
`evaluate` — e.g. `mcp_council_query` inside Hermes. Set
`COUNCIL_LEGACY_TOOL_NAMES=0` to hide the deprecated `council_*` aliases.

> Replace `/ABS/PATH` with your checkout. The server's shebang already points at
> the Hermes venv Python; if you relocate it, run it via
> `/path/to/python -m hermes_council.server` with `PYTHONPATH=$COUNCIL_SRC/libs`.

---

## Hermes Agent (native)

`~/.hermes/config.yaml`:

```yaml
mcp_servers:
  council:
    command: /ABS/PATH/council/src/bin/hermes-council-server
    env:
      COUNCIL_SRC: /ABS/PATH/council/src
      COUNCIL_WORKSPACE: /ABS/PATH/council/workspace
      COUNCIL_PROVIDER: hermes
      COUNCIL_MODEL: claude-opus-4.7
```

Then `/reload-mcp` (or restart). Or use the CLI: `hermes mcp add`.

## Claude Desktop

`~/Library/Application Support/Claude/claude_desktop_config.json` (macOS) ·
`%APPDATA%\Claude\claude_desktop_config.json` (Windows):

```json
{
  "mcpServers": {
    "council": {
      "command": "/ABS/PATH/council/src/bin/hermes-council-server",
      "args": [],
      "env": {
        "COUNCIL_SRC": "/ABS/PATH/council/src",
        "COUNCIL_WORKSPACE": "/ABS/PATH/council/workspace",
        "COUNCIL_PROVIDER": "hermes",
        "COUNCIL_MODEL": "claude-opus-4.7"
      }
    }
  }
}
```

## Claude Code (CLI)

```bash
claude mcp add council \
  --env COUNCIL_SRC=/ABS/PATH/council/src \
  --env COUNCIL_WORKSPACE=/ABS/PATH/council/workspace \
  --env COUNCIL_PROVIDER=hermes \
  -- /ABS/PATH/council/src/bin/hermes-council-server
```

Or commit a project `.mcp.json` with the same `mcpServers` block as Claude Desktop.

## GitHub Copilot (VS Code agent mode) & VS Code native MCP

VS Code uses a `servers` key (not `mcpServers`). Workspace `.vscode/mcp.json` or
your user `mcp.json`:

```json
{
  "servers": {
    "council": {
      "type": "stdio",
      "command": "/ABS/PATH/council/src/bin/hermes-council-server",
      "args": [],
      "env": {
        "COUNCIL_SRC": "/ABS/PATH/council/src",
        "COUNCIL_WORKSPACE": "/ABS/PATH/council/workspace",
        "COUNCIL_PROVIDER": "hermes",
        "COUNCIL_MODEL": "claude-opus-4.7"
      }
    }
  }
}
```

Reload, open Copilot Chat → **Agent** mode → the Council tools appear in the
tools picker. For the HTTP transport instead of stdio:

```json
{ "servers": { "council": { "type": "http", "url": "http://127.0.0.1:8848/mcp" } } }
```

(run `hermes-council-server --http` first).

## GitHub Copilot CLI

Add via the CLI's MCP configuration (the `/mcp` command or its
`mcp-config.json`), using the same command + env as above. The Copilot CLI
prefixes tools by server name, so they surface as `council.query`, `council.gate`, …

## Gemini CLI

`~/.gemini/settings.json`:

```json
{
  "mcpServers": {
    "council": {
      "command": "/ABS/PATH/council/src/bin/hermes-council-server",
      "args": [],
      "env": {
        "COUNCIL_SRC": "/ABS/PATH/council/src",
        "COUNCIL_WORKSPACE": "/ABS/PATH/council/workspace",
        "COUNCIL_PROVIDER": "gemini-cli"
      }
    }
  }
}
```

Verify with `/mcp list` inside the Gemini CLI.

## Codex CLI (OpenAI)

`~/.codex/config.toml`:

```toml
[mcp_servers.council]
command = "/ABS/PATH/council/src/bin/hermes-council-server"
args = []
env = { COUNCIL_SRC = "/ABS/PATH/council/src", COUNCIL_WORKSPACE = "/ABS/PATH/council/workspace", COUNCIL_PROVIDER = "codex-cli", COUNCIL_MODEL = "gpt-5.3-codex" }
```

Then `codex` picks it up on next launch (`/mcp` to confirm).

## Antigravity (agy)

Antigravity is a VS Code-family editor and reads the Codeium/VS Code-style MCP
config. Add through **Settings → MCP** (import JSON) or its `mcp_config.json`:

```json
{
  "mcpServers": {
    "council": {
      "command": "/ABS/PATH/council/src/bin/hermes-council-server",
      "args": [],
      "env": {
        "COUNCIL_SRC": "/ABS/PATH/council/src",
        "COUNCIL_WORKSPACE": "/ABS/PATH/council/workspace",
        "COUNCIL_PROVIDER": "hermes",
        "COUNCIL_MODEL": "gemini-3-pro"
      }
    }
  }
}
```

## Cursor

`~/.cursor/mcp.json` (global) or `.cursor/mcp.json` (project):

```json
{
  "mcpServers": {
    "council": {
      "command": "/ABS/PATH/council/src/bin/hermes-council-server",
      "args": [],
      "env": {
        "COUNCIL_SRC": "/ABS/PATH/council/src",
        "COUNCIL_WORKSPACE": "/ABS/PATH/council/workspace",
        "COUNCIL_PROVIDER": "hermes",
        "COUNCIL_MODEL": "claude-opus-4.7"
      }
    }
  }
}
```

Cursor → Settings → MCP → enable **council**.

## Zed

`settings.json` → `context_servers`:

```json
{
  "context_servers": {
    "council": {
      "command": {
        "path": "/ABS/PATH/council/src/bin/hermes-council-server",
        "args": [],
        "env": {
          "COUNCIL_SRC": "/ABS/PATH/council/src",
          "COUNCIL_WORKSPACE": "/ABS/PATH/council/workspace",
          "COUNCIL_PROVIDER": "hermes"
        }
      }
    }
  }
}
```

## IntelliJ IDEA / JetBrains AI Assistant

Settings → **Tools → AI Assistant → Model Context Protocol (MCP)** → **Add**.
Choose **As JSON** and paste:

```json
{
  "command": "/ABS/PATH/council/src/bin/hermes-council-server",
  "args": [],
  "env": {
    "COUNCIL_SRC": "/ABS/PATH/council/src",
    "COUNCIL_WORKSPACE": "/ABS/PATH/council/workspace",
    "COUNCIL_PROVIDER": "hermes",
    "COUNCIL_MODEL": "claude-opus-4.7"
  }
}
```

Enable Council in the AI Assistant tools list. (JetBrains 2025.1+; the MCP panel
also accepts an SSE/HTTP URL — `http://127.0.0.1:8848/sse` after
`hermes-council-server --sse`.)

## Remote / networked clients (HTTP or SSE)

Run a transport server once:

```bash
COUNCIL_HTTP_HOST=0.0.0.0 COUNCIL_HTTP_PORT=8848 hermes-council-server --http   # or --sse
```

Then point any HTTP/SSE-capable MCP client at `http://HOST:8848/mcp` (streamable
HTTP) or `http://HOST:8848/sse`. For plain (non-MCP) HTTP clients, use the REST
API instead — see `examples/api_usage.md` and `openapi.yaml`.

> Security: bind loopback by default and front HTTP/SSE with a TLS-terminating
> reverse proxy + auth for anything beyond localhost. The Council deliberates on
> whatever you send it — do not pipe secrets you would not log.

---

### Verify any client

After registering, ask the agent to run a gate:

> "Use the council gate tool: action = delete the production database, risk_level = critical."

You should get a structured `deny` verdict with `required_checks` — confirming
the server is wired and reachable.
