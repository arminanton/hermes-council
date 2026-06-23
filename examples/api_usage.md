# Using the Hermes Council REST API

Start the API server:

```bash
hermes-council-server --api          # binds COUNCIL_HTTP_HOST:COUNCIL_HTTP_PORT (default 127.0.0.1:8848)
# optional auth:
COUNCIL_API_TOKEN=secret hermes-council-server --api
```

OpenAPI spec is served live at `GET /openapi.json` and `GET /openapi.yaml`
(also shipped as `openapi.yaml` in the repo root). Import it into Postman,
Insomnia, or generate a typed client with `openapi-generator`.

## Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET  | `/v1/health` | Liveness + tool list (no auth) |
| GET  | `/openapi.json` · `/openapi.yaml` | API spec |
| GET  | `/v1/daemon/status` | Daemon ping + active runs |
| GET  | `/v1/runs` | Active/cached runs |
| POST | `/v1/council/{tool}` | Run a tool (`query`,`gate`,`preflight`,`review_plan`,`review_diff`,`review_claim`,`decision`,`evaluate`) |

## curl

```bash
# health
curl -s http://127.0.0.1:8848/v1/health | jq

# fast safety gate
curl -s -X POST http://127.0.0.1:8848/v1/council/gate \
  -H 'content-type: application/json' \
  -d '{"action":"DROP TABLE analytics on production","risk_level":"critical"}' | jq

# low-latency verdict-only
curl -s -X POST http://127.0.0.1:8848/v1/council/gate \
  -H 'content-type: application/json' \
  -d '{"action":"merge auth-bypass diff","risk_level":"critical","verdict_only":true}' | jq

# adversarial query with peer review
curl -s -X POST http://127.0.0.1:8848/v1/council/query \
  -H 'content-type: application/json' \
  -d '{"question":"Should we rewrite the monolith in Rust?","preset":"adversarial","peer_review":true}' | jq '.verdict, .confidence'

# fact-check WITH evidence (SSRF-guarded fetch + citation scoring)
curl -s -X POST http://127.0.0.1:8848/v1/council/query \
  -H 'content-type: application/json' \
  -d '{"question":"Does RFC 6598 reserve 100.64.0.0/10? https://www.rfc-editor.org/rfc/rfc6598","evidence_search":true}' \
  | jq '{verdict, verified_sources, citation: .meta.citation_quality}'

# with a bearer token
curl -s http://127.0.0.1:8848/v1/daemon/status -H 'authorization: Bearer secret' | jq
```

## Python (httpx)

```python
import httpx

base = "http://127.0.0.1:8848"
with httpx.Client(base_url=base, timeout=600) as c:
    r = c.post("/v1/council/review_plan", json={
        "plan": "1) MD5 password hashing 2) deploy Friday 5pm 3) no rollback",
        "objective": "ship auth", "risk_level": "high", "mode": "deep",
    })
    out = r.json()
    print(out["verdict"], out["confidence"])
    print(out["arbiter"]["required_checks"])
```

## In-process (no server) — same durable daemon

```python
from hermes_council.server import call_tool      # delegates to the daemon, falls back in-process
print(call_tool("gate", {"action": "rm -rf /var", "risk_level": "critical"})["gate"])

from hermes_council.rl import CouncilEvaluator    # rewards + DPO pairs
ev = CouncilEvaluator(mode="standard", peer_review=True)
v = ev.evaluate(content="Ship after tests pass.", question="Safe?")
print(ev.normalized_reward(v), ev.dpo_pairs(v.raw))
```

## MCP over HTTP / SSE (for MCP clients, not plain REST)

```bash
hermes-council-server --http   # streamable-HTTP MCP at  http://HOST:PORT/mcp
hermes-council-server --sse    # SSE MCP transport
```

Point any MCP client that supports HTTP/SSE transport at `http://127.0.0.1:8848/mcp`.
See `examples/integrations.md` for per-client configuration.

## Notes

- Deep/peer-review calls take longer (more model calls). Use `gate` /
  `verdict_only` / `fast` for low-latency checks. See
  `examples/benchmark_matrix.md` for measured timings.
- The API delegates to the durable daemon: identical requests are de-duplicated
  and cached, so retries are cheap and a dropped connection never orphans work.
