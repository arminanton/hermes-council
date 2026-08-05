"""Offline tests for evidence retrieval, SSRF guards, and citation scoring (F2/F3)."""

from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("COUNCIL_SRC", str(SRC))


def test_ssrf_ip_classification():
    from council import evidence as E

    public = ["8.8.8.8", "1.1.1.1", "9.9.9.9", "::ffff:8.8.8.8"]
    blocked = [
        "127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.169.254", "172.16.0.1",
        "0.0.0.0", "224.0.0.1", "::1", "fe80::1", "::ffff:127.0.0.1",
        "100.64.0.1", "198.18.0.5", "203.0.113.9", "192.0.2.1",
    ]
    assert all(E._ip_is_public(ip) for ip in public)
    assert not any(E._ip_is_public(ip) for ip in blocked)


def test_ssrf_url_validation_blocks_dangerous():
    from council import evidence as E

    for url in [
        "http://127.0.0.1/x", "http://localhost/x", "http://169.254.169.254/meta",
        "http://10.0.0.1/", "http://[::1]/", "ftp://example.com/", "file:///etc/passwd",
        "http://0.0.0.0/", "http://192.168.0.1/admin",
    ]:
        with pytest.raises(E.BlockedURLError):
            E._validate_url(url)


def test_fetch_evidence_records_blocked_urls_without_network():
    from council import evidence as E

    bundle = E.fetch_evidence(["http://127.0.0.1/secret", "http://10.1.2.3/"])
    assert bundle.verified_sources == []
    assert len(bundle.evidence_errors) == 2
    assert all("non-public" in e["reason"] or "IP" in e["reason"] for e in bundle.evidence_errors)


def test_citation_scoring_ranks_authoritative_relevant_first():
    from council import evidence as E

    bundle = E.EvidenceBundle()
    bundle.verified_sources = [
        E.VerifiedSource(url="https://www.nih.gov/s", title="t",
                         snippet="garbage collection latency throughput benchmark profiling data services", bytes=900, fetched_at="now"),
        E.VerifiedSource(url="https://blog.example.com/x", title="t",
                         snippet="cats weather unrelated musings", bytes=80, fetched_at="now"),
    ]
    claim = "garbage collection latency hurts throughput in high traffic services"
    scored = E.score_sources(bundle, claim)
    assert scored[0]["url"].endswith("nih.gov/s")
    assert scored[0]["citation_quality"] > scored[1]["citation_quality"]
    assert 0.0 <= E.citation_quality_aggregate(scored) <= 1.0


def test_evidence_wired_into_run_council_blocks_private(monkeypatch, tmp_path):
    monkeypatch.setenv("COUNCIL_WORKSPACE", str(tmp_path / "ws"))
    monkeypatch.setenv("COUNCIL_PROVIDER", "offline")
    monkeypatch.setenv("COUNCIL_MODEL", "offline-same-model")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    from council.server import _call_tool_inprocess

    r = _call_tool_inprocess("query", {"question": "Check http://127.0.0.1/x", "mode": "fast", "evidence_search": True})
    assert r.get("verdict")  # council still produced a verdict
    assert r.get("verified_sources") == []
    assert any("IP" in e["reason"] or "non-public" in e["reason"] for e in r.get("evidence_errors", []))


def test_accuracy_ceiling_relaxes_with_quality_citations():
    from council.deliberation import _enforce_accuracy_ceiling

    delibs = [{"confidence": 0.8, "sources": [], "parse_ok": True}]
    arb = {"parse_ok": True}
    _, _, cap_no = _enforce_accuracy_ceiling(delibs, arb, evidence_quality=0.0)
    _, _, cap_hi = _enforce_accuracy_ceiling(delibs, arb, evidence_quality=0.8)
    assert cap_hi > cap_no  # verified citations lift the ceiling


# --------------------------------------------------------------------------- #
# verification receipts as first-class evidence                                #
# --------------------------------------------------------------------------- #
def test_format_receipts_quality_and_block():
    from council.deliberation import _format_receipts

    block, quality, summary = _format_receipts([
        {"criterion_id": "C01", "command": "pytest -q", "status": "pass", "exit_code": 0, "stdout_tail": "10 passed"},
        {"criterion_id": "C02", "command": "ruff check", "status": "fail", "exit_code": 1, "stderr_tail": "E501"},
    ])
    assert summary == {"total": 2, "passed": 1, "failed": 1, "satisfied_ids": ["C01"]}
    assert quality == 0.5  # 1 of 2 real checks passed
    assert "ENGINE VERIFICATION RECEIPTS" in block
    assert "C01" in block and "PASS" in block
    assert "C02" in block and "FAIL" in block


def test_format_receipts_all_pass_is_full_quality():
    from council.deliberation import _format_receipts

    _, quality, summary = _format_receipts([
        {"criterion_id": "C01", "command": "true", "status": "pass", "exit_code": 0},
        {"criterion_id": "C02", "command": "test 1 = 1", "status": "pass", "exit_code": 0},
    ])
    assert quality == 1.0
    assert summary["satisfied_ids"] == ["C01", "C02"]


def test_format_receipts_refused_does_not_count():
    from council.deliberation import _format_receipts

    # refused/skipped are excluded from the denominator (no real check ran)
    _, quality, summary = _format_receipts([
        {"criterion_id": "C01", "command": "rm -rf /", "status": "refused"},
    ])
    assert quality == 0.0
    assert summary["passed"] == 0


def test_receipts_relax_ceiling_like_citations():
    # the receipt quality feeds the SAME evidence_quality knob, so a passing receipt
    # lifts the accuracy ceiling exactly like a verified citation does.
    from council.deliberation import _enforce_accuracy_ceiling, _format_receipts

    _, q, _ = _format_receipts([{"criterion_id": "C01", "command": "pytest", "status": "pass", "exit_code": 0}])
    delibs = [{"confidence": 0.8, "sources": [], "parse_ok": True}]
    arb = {"parse_ok": True}
    _, _, cap_no = _enforce_accuracy_ceiling(delibs, arb, evidence_quality=0.0)
    _, _, cap_hi = _enforce_accuracy_ceiling(delibs, arb, evidence_quality=q)
    assert cap_hi > cap_no


# --------------------------------------------------------------------------- #
# web-evidence fold: pluggable search backend + skill-backed sources           #
# --------------------------------------------------------------------------- #
def test_register_search_backend_overrides_ddg(monkeypatch):
    from council import evidence as E

    called = {}

    def fake_search(query, limit):
        called["q"] = query
        called["limit"] = limit
        return ["https://example.com/a", "https://example.com/b", "not-a-url"]

    monkeypatch.setattr(E, "_SEARCH_BACKEND", fake_search)
    urls, backend = E._run_search("how to foo", timeout=1.0, limit=5)
    assert backend == "web_search"
    assert urls == ["https://example.com/a", "https://example.com/b"]  # non-url dropped
    assert called == {"q": "how to foo", "limit": 5}


def test_search_backend_failure_falls_back_to_ddg(monkeypatch):
    from council import evidence as E

    def boom(query, limit):
        raise RuntimeError("backend down")

    ddg_called = {}

    def fake_ddg(query, *, timeout, limit=5):
        ddg_called["q"] = query
        return ["https://fallback.example/x"]

    monkeypatch.setattr(E, "_SEARCH_BACKEND", boom)
    monkeypatch.setattr(E, "_duckduckgo_search", fake_ddg)
    urls, backend = E._run_search("q", timeout=1.0, limit=5)
    assert backend == "duckduckgo"
    assert urls == ["https://fallback.example/x"]
    assert ddg_called["q"] == "q"


def test_register_evidence_source_and_query():
    from council import evidence as E

    def jira(query):
        return [
            {"title": "PDD-2271", "snippet": "owner-gated cutover pending sign-off", "url": "https://jira/PDD-2271"},
            {"title": "noise", "snippet": ""},  # dropped (no snippet)
        ]

    E.register_evidence_source("jira", jira)
    try:
        assert "jira" in E.registered_evidence_sources()
        rows = E._query_evidence_source("jira", "cutover", max_items=5)
        assert len(rows) == 1
        assert rows[0].title == "PDD-2271"
        assert rows[0].url == "https://jira/PDD-2271"
        assert "sign-off" in rows[0].snippet
    finally:
        E._EVIDENCE_SOURCES.pop("jira", None)


def test_evidence_source_without_url_gets_provenance_handle():
    from council import evidence as E

    E.register_evidence_source("splunk", lambda q: [{"title": "idx", "snippet": "5 events matched"}])
    try:
        rows = E._query_evidence_source("splunk", "errors", max_items=3)
        assert rows[0].url == "source:splunk"  # provenance handle, not a fetched URL
    finally:
        E._EVIDENCE_SOURCES.pop("splunk", None)


def test_unregistered_source_raises_and_fetch_evidence_records_error():
    from council import evidence as E

    with pytest.raises(E.BlockedURLError):
        E._query_evidence_source("nope", "q", max_items=1)

    # fetch_evidence must record the error, never raise
    bundle = E.fetch_evidence(sources=["nope"], search_query="x")
    assert any(e["url"] == "source:nope" for e in bundle.evidence_errors)


def test_register_evidence_source_ignores_bad_input():
    from council import evidence as E

    before = E.registered_evidence_sources()
    E.register_evidence_source("", lambda q: [])
    E.register_evidence_source("x", None)
    assert E.registered_evidence_sources() == before


def test_search_backend_urls_still_ssrf_validated(monkeypatch):
    # The security-critical property: a malicious/compromised search backend that
    # returns a private-range URL (e.g. the cloud metadata IP) must be blocked by the
    # SSRF guard before any socket opens. The hook can NOT smuggle a target past it.
    from council import evidence as E

    monkeypatch.setenv("COUNCIL_EVIDENCE_SEARCH", "1")
    monkeypatch.setattr(E, "_SEARCH_BACKEND",
                        lambda q, l: ["http://169.254.169.254/latest/meta-data/"])
    bundle = E.fetch_evidence(search_query="aws creds")
    assert bundle.verified_sources == []
    assert any("169.254.169.254" in e["url"] for e in bundle.evidence_errors)
