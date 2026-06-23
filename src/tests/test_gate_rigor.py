"""Regression tests for the opt-in gate-class anti-sycophancy rigor knobs.

The gate/preflight tools default to mode=fast / no peer review / no panel
(cheap, deterministic, unchanged from the original). An operator can opt the
terminal gate into a stronger anti-sycophancy posture via env:

  COUNCIL_GATE_MODE         fast|standard|deep
  COUNCIL_GATE_PEER_REVIEW  0|1
  COUNCIL_GATE_PANEL        <panel name>

These tests pin the env resolution (_gate_rigor) and the defensive panel
fallback (_panel_available), without invoking a live model.
"""

import os

import pytest

from hermes_council.deliberation import _gate_rigor, _panel_available


@pytest.fixture(autouse=True)
def _clean_gate_env():
    saved = {k: os.environ.get(k) for k in
             ("COUNCIL_GATE_MODE", "COUNCIL_GATE_PEER_REVIEW", "COUNCIL_GATE_PANEL")}
    for k in saved:
        os.environ.pop(k, None)
    yield
    for k, v in saved.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v


def test_default_is_cheap_and_unchanged():
    # No env set -> exactly the original behavior: fast, no peer, no panel.
    assert _gate_rigor() == ("fast", False, None)


def test_mode_opt_in():
    os.environ["COUNCIL_GATE_MODE"] = "deep"
    assert _gate_rigor() == ("deep", False, None)


def test_mode_invalid_falls_back_to_fast():
    os.environ["COUNCIL_GATE_MODE"] = "ultra"  # not a real mode
    assert _gate_rigor()[0] == "fast"


def test_peer_review_opt_in():
    os.environ["COUNCIL_GATE_PEER_REVIEW"] = "1"
    assert _gate_rigor()[1] is True
    os.environ["COUNCIL_GATE_PEER_REVIEW"] = "off"
    assert _gate_rigor()[1] is False


def test_panel_opt_in():
    os.environ["COUNCIL_GATE_PANEL"] = "ship_gate_audited"
    assert _gate_rigor()[2] == "ship_gate_audited"


def test_recommended_strong_terminal_gate():
    os.environ["COUNCIL_GATE_MODE"] = "deep"
    os.environ["COUNCIL_GATE_PEER_REVIEW"] = "1"
    os.environ["COUNCIL_GATE_PANEL"] = "ship_gate_audited"
    assert _gate_rigor() == ("deep", True, "ship_gate_audited")


def test_panel_available_none_is_ok():
    # No panel requested -> always "available" (means: use mode-only).
    assert _panel_available(None) is True


def test_panel_available_unknown_is_false():
    # A bogus panel name must report unavailable so the gate degrades instead
    # of raising.
    assert _panel_available("definitely-not-a-real-panel-xyz") is False
