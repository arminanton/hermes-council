"""Client for the Hermes Council daemon, with transparent auto-start.

Used by the stdio adapter (:mod:`hermes_council.server`) to delegate a tool call
to the long-lived daemon, and by the ``--daemon-status`` / watchdog tooling.

Design contract: ``call_via_daemon`` returns ``None`` only when the daemon is
genuinely unusable (cannot start / submit fails). In that case the caller must
fall back to the in-process path so the council never goes dark. Once a job is
submitted, this client stays with the daemon and polls in short increments — so
a client-side transport drop cannot orphan the work (it keeps running in the
daemon and a re-issue re-joins it by content hash).
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from .daemon import pid_path, socket_path
from .runstore import ceiling_for


def _request(req: dict[str, Any], timeout: float = 10.0) -> dict[str, Any] | None:
    path = socket_path()
    try:
        c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        c.settimeout(timeout)
        c.connect(str(path))
        c.sendall((json.dumps(req, ensure_ascii=False) + "\n").encode("utf-8"))
        buf = bytearray()
        while True:
            b = c.recv(1 << 20)
            if not b:
                break
            buf.extend(b)
            if b"\n" in b:
                break
        c.close()
        if not buf.strip():
            return None
        return json.loads(buf.decode("utf-8"))
    except Exception:
        return None


def ping() -> dict[str, Any] | None:
    return _request({"op": "ping"}, timeout=2.0)


def _alive() -> bool:
    r = ping()
    return bool(r and r.get("ok"))


def _spawn_daemon() -> None:
    src = os.environ.get("COUNCIL_SRC", "").strip()
    libs = str(Path(src) / "libs") if src else str(Path(__file__).resolve().parents[1])
    boot = (
        "import sys;"
        f"sys.path.insert(0, {libs!r});"
        "from hermes_council.daemon import main;"
        "raise SystemExit(main())"
    )
    log = socket_path().parent / "council-daemon.log"
    try:
        logf = open(log, "ab", buffering=0)
    except Exception:
        logf = subprocess.DEVNULL
    try:
        subprocess.Popen(
            [sys.executable, "-c", boot],
            stdin=subprocess.DEVNULL,
            stdout=logf,
            stderr=logf,
            start_new_session=True,  # detach: survives this stdio server's lifecycle
            env=os.environ.copy(),
            close_fds=True,
        )
    except Exception:
        pass


def ensure_daemon(timeout: float = 8.0) -> bool:
    """Return True if a daemon is (or becomes) reachable. Spawns one if needed."""
    if os.environ.get("COUNCIL_DAEMON", "1").strip() in {"0", "false", "no", "off"}:
        return False
    if _alive():
        return True
    lock_path = socket_path().parent / "council-daemon.spawn.lock"
    try:
        import fcntl

        lock = open(lock_path, "w")
        fcntl.flock(lock, fcntl.LOCK_EX)
    except Exception:
        lock = None
    try:
        if _alive():
            return True
        _spawn_daemon()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if _alive():
                return True
            time.sleep(0.2)
        return _alive()
    finally:
        if lock is not None:
            try:
                import fcntl

                fcntl.flock(lock, fcntl.LOCK_UN)
                lock.close()
            except Exception:
                pass


def _error_result(tool: str, args: dict[str, Any], message: str) -> dict[str, Any]:
    """A council-shaped error payload so the agent gets a clear, parseable miss."""
    return {
        "question": str(args.get("question") or args.get("action") or args.get("claim") or ""),
        "verdict": "error",
        "confidence": 0.0,
        "error": message,
        "meta": {"mode": str(args.get("mode", "standard")), "via": "daemon", "ok": False},
    }


def call_via_daemon(tool: str, args: dict[str, Any]) -> dict[str, Any] | None:
    """Delegate ``tool``/``args`` to the daemon. Returns the result dict, or
    ``None`` if the daemon is unusable (caller should fall back in-process)."""
    if not ensure_daemon():
        return None
    sub = _request({"op": "submit", "tool": tool, "args": args}, timeout=15.0)
    if not sub or not sub.get("ok"):
        return None
    key = sub["job_key"]
    mode = str(args.get("mode", "standard"))
    # Generous overall budget: the daemon's own reaper enforces the real ceiling;
    # we just need to outlast it so we observe the cancelled/error result.
    deadline = time.monotonic() + ceiling_for(mode) + 180.0
    misses = 0
    while True:
        res = _request({"op": "result", "job_key": key, "wait_s": 5.0}, timeout=20.0)
        if res is None:
            misses += 1
            if misses == 1 and not _alive():
                # Daemon vanished before doing any work we can recover — fall back.
                return None
            if time.monotonic() > deadline:
                return _error_result(tool, args, "daemon unreachable while awaiting result")
            time.sleep(1.0)
            continue
        misses = 0
        status = res.get("status")
        if status == "done":
            return res.get("result")
        if status in ("error", "cancelled"):
            return _error_result(tool, args, res.get("error") or status)
        if status == "missing":
            return None
        if time.monotonic() > deadline:
            _request({"op": "cancel", "job_key": key, "reason": "adapter deadline"}, timeout=5.0)
            return _error_result(tool, args, f"exceeded adapter deadline for mode={mode}")


def status() -> dict[str, Any] | None:
    return _request({"op": "status"}, timeout=5.0)
