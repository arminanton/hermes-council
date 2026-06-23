"""Plain REST API for Hermes Council (starlette + uvicorn).

A networked alternative to the stdio/HTTP-MCP transports for clients that just
want JSON over HTTP (web apps, CI jobs, other services). Every endpoint
delegates to :func:`hermes_council.server.call_tool`, so it inherits the durable
daemon (re-attach, single-flight dedup, self-recovery) with in-process fallback.

Run: ``hermes-council-server --api``  (host/port via COUNCIL_HTTP_HOST/PORT).
Optional bearer auth via ``COUNCIL_API_TOKEN``. Binds loopback by default; put a
TLS-terminating reverse proxy in front for remote exposure.
"""

from __future__ import annotations

import json
import os
from typing import Any


def _token_ok(request) -> bool:
    token = os.environ.get("COUNCIL_API_TOKEN", "").strip()
    if not token:
        return True  # no token configured -> open (loopback only by default)
    auth = request.headers.get("authorization", "")
    return auth.strip() == f"Bearer {token}"


def build_app():
    """Construct the Starlette app. Imported lazily so the package works without
    starlette installed (the stdio MCP path has no such dependency)."""
    from starlette.applications import Starlette
    from starlette.requests import Request
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    from . import server as _server

    _TOOLS = {
        "query", "gate", "preflight", "review_plan", "review_diff",
        "review_claim", "decision", "evaluate",
    }

    async def _run_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
        import anyio

        return await anyio.to_thread.run_sync(lambda: _server.call_tool(name, args))

    async def health(_request: Request) -> JSONResponse:
        return JSONResponse({"ok": True, "service": "hermes-council", "tools": sorted(_TOOLS)})

    def _spec_path() -> "Path | None":
        from pathlib import Path

        from .paths import get_paths

        candidates = [
            get_paths().src.parent / "openapi.yaml",          # council/openapi.yaml
            Path(__file__).resolve().parents[3] / "openapi.yaml",
        ]
        for c in candidates:
            if c.exists():
                return c
        return None

    async def openapi_yaml(_request: Request):
        from starlette.responses import PlainTextResponse, Response

        p = _spec_path()
        if p is None:
            return JSONResponse({"error": "openapi.yaml not found"}, status_code=404)
        return PlainTextResponse(p.read_text(encoding="utf-8"), media_type="application/yaml")

    async def openapi_json(_request: Request) -> JSONResponse:
        p = _spec_path()
        if p is None:
            return JSONResponse({"error": "openapi.yaml not found"}, status_code=404)
        try:
            import yaml  # type: ignore

            return JSONResponse(yaml.safe_load(p.read_text(encoding="utf-8")))
        except Exception as exc:  # noqa: BLE001
            return JSONResponse({"error": f"cannot render JSON (need pyyaml): {exc}"}, status_code=501)

    async def daemon_status(request: Request) -> JSONResponse:
        if not _token_ok(request):
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        from .daemon_client import ping, status

        return JSONResponse({"ping": ping(), "status": status()})

    async def runs(request: Request) -> JSONResponse:
        if not _token_ok(request):
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        from .daemon_client import status as _status

        st = _status() or {}
        return JSONResponse({"runs": st.get("runs", [])})

    async def call(request: Request) -> JSONResponse:
        if not _token_ok(request):
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        tool = _server._normalize_tool_name(request.path_params["tool"])
        if tool not in _TOOLS:
            return JSONResponse({"error": f"unknown tool: {tool}"}, status_code=404)
        try:
            body = await request.body()
            args = json.loads(body) if body.strip() else {}
            if not isinstance(args, dict):
                raise ValueError("body must be a JSON object")
        except Exception as exc:  # noqa: BLE001
            return JSONResponse({"error": f"bad request: {exc}"}, status_code=400)
        try:
            result = await _run_tool(tool, args)
            return JSONResponse(result)
        except Exception as exc:  # noqa: BLE001
            return JSONResponse({"error": f"{type(exc).__name__}: {exc}"}, status_code=500)

    routes = [
        Route("/v1/health", health, methods=["GET"]),
        Route("/openapi.yaml", openapi_yaml, methods=["GET"]),
        Route("/openapi.json", openapi_json, methods=["GET"]),
        Route("/v1/daemon/status", daemon_status, methods=["GET"]),
        Route("/v1/runs", runs, methods=["GET"]),
        Route("/v1/council/{tool}", call, methods=["POST"]),
    ]
    return Starlette(routes=routes)


def serve() -> int:
    try:
        import uvicorn
    except Exception as exc:  # pragma: no cover
        raise SystemExit(f"REST API needs uvicorn+starlette. Detail: {exc}")
    host = os.environ.get("COUNCIL_HTTP_HOST", "127.0.0.1")
    try:
        port = int(os.environ.get("COUNCIL_HTTP_PORT", "8848"))
    except (TypeError, ValueError):
        port = 8848
    uvicorn.run(build_app(), host=host, port=port, log_level=os.environ.get("COUNCIL_API_LOG_LEVEL", "info"))
    return 0
