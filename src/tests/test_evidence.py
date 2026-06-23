"""Offline tests for evidence retrieval, SSRF guards, and citation scoring (F2/F3)."""

from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("COUNCIL_SRC", str(SRC))


def test_ssrf_ip_classification():
    from hermes_council import evidence as E

    public = ["8.8.8.8", "1.1.1.1", "9.9.9.9", "::ffff:8.8.8.8"]
    blocked = [
        "127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.169.254", "172.16.0.1",
        "0.0.0.0", "224.0.0.1", "::1", "fe80::1", "::ffff:127.0.0.1",
        "100.64.0.1", "198.18.0.5", "203.0.113.9", "192.0.2.1",
    ]
    assert all(E._ip_is_public(ip) for ip in public)
    assert not any(E._ip_is_public(ip) for ip in blocked)


def test_ssrf_url_validation_blocks_dangerous():
    from hermes_council import evidence as E

    for url in [
        "http://127.0.0.1/x", "http://localhost/x", "http://169.254.169.254/meta",
        "http://10.0.0.1/", "http://[::1]/", "ftp://example.com/", "file:///etc/passwd",
        "http://0.0.0.0/", "http://192.168.0.1/admin",
    ]:
        with pytest.raises(E.BlockedURLError):
            E._validate_url(url)


def test_fetch_evidence_records_blocked_urls_without_network():
    from hermes_council import evidence as E

    bundle = E.fetch_evidence(["http://127.0.0.1/secret", "http://10.1.2.3/"])
    assert bundle.verified_sources == []
    assert len(bundle.evidence_errors) == 2
    assert all("non-public" in e["reason"] or "IP" in e["reason"] for e in bundle.evidence_errors)


def test_citation_scoring_ranks_authoritative_relevant_first():
    from hermes_council import evidence as E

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
    from hermes_council.server import _call_tool_inprocess

    r = _call_tool_inprocess("query", {"question": "Check http://127.0.0.1/x", "mode": "fast", "evidence_search": True})
    assert r.get("verdict")  # council still produced a verdict
    assert r.get("verified_sources") == []
    assert any("IP" in e["reason"] or "non-public" in e["reason"] for e in r.get("evidence_errors", []))


def test_accuracy_ceiling_relaxes_with_quality_citations():
    from hermes_council.deliberation import _enforce_accuracy_ceiling

    delibs = [{"confidence": 0.8, "sources": [], "parse_ok": True}]
    arb = {"parse_ok": True}
    _, _, cap_no = _enforce_accuracy_ceiling(delibs, arb, evidence_quality=0.0)
    _, _, cap_hi = _enforce_accuracy_ceiling(delibs, arb, evidence_quality=0.8)
    assert cap_hi > cap_no  # verified citations lift the ceiling
