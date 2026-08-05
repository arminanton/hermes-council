from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .resources import load_effective_yaml, resolve_resource_report


@dataclass(frozen=True)
class Roster:
    personas: dict[str, dict[str, Any]]
    policy_summary: list[dict[str, Any]]


@dataclass(frozen=True)
class Panels:
    panels: dict[str, dict[str, Any]]
    modes: dict[str, str]
    presets: dict[str, str]
    policy_summary: list[dict[str, Any]]


@dataclass(frozen=True)
class PanelSelection:
    name: str
    deliberators: list[str]
    arbiter: str
    second_pass: bool = False


def load_effective_roster() -> Roster:
    data = load_effective_yaml("personas/persona-roster.yaml")
    report = resolve_resource_report("personas/persona-roster.yaml")
    personas = data.get("personas", {})
    if not isinstance(personas, dict):
        raise ValueError("persona roster must contain a personas mapping")
    return Roster(personas=personas, policy_summary=report.policy_summary)


def load_effective_panels() -> Panels:
    data = load_effective_yaml("panels/panels.yaml")
    report = resolve_resource_report("panels/panels.yaml")
    panels = data.get("panels", {})
    modes = data.get("modes", {})
    presets = data.get("presets", {})
    if not isinstance(panels, dict):
        raise ValueError("panels file must contain a panels mapping")
    if not isinstance(modes, dict):
        modes = {}
    if not isinstance(presets, dict):
        presets = {}
    return Panels(panels=panels, modes=modes, presets=presets, policy_summary=report.policy_summary)


def _default_arbiter(roster: Roster) -> str:
    for name, meta in roster.personas.items():
        if str(meta.get("kind", "")).lower() == "arbiter" or name == "arbiter":
            return name
    return "arbiter"


def _validate_personas(names: list[str], roster: Roster) -> None:
    missing = [name for name in names if name not in roster.personas]
    if missing:
        raise ValueError(f"Unknown Council persona(s): {', '.join(missing)}. Available: {', '.join(sorted(roster.personas))}")


def select_panel(*, mode: str = "standard", personas: list[str] | None = None, panel: str | None = None, preset: str | None = None, roster: Roster | None = None, panels: Panels | None = None) -> PanelSelection:
    roster = roster or load_effective_roster()
    panels = panels or load_effective_panels()
    if personas:
        _validate_personas(personas, roster)
        return PanelSelection(name="explicit", deliberators=list(personas), arbiter=_default_arbiter(roster), second_pass=False)

    if preset and not panel:
        resolved = panels.presets.get(preset) or (preset if preset in panels.panels else None)
        if resolved is None:
            available = sorted(set(panels.presets) | set(panels.panels))
            raise ValueError(f"Unknown Council preset {preset!r}. Available: {', '.join(available)}")
        panel = resolved

    panel_name = panel or panels.modes.get(mode, mode)
    if mode == "standard" and not panel:
        panel_name = panels.modes.get("standard", "truth")
    if panel_name not in panels.panels:
        raise ValueError(f"Unknown Council panel {panel_name!r}. Available: {', '.join(sorted(panels.panels))}")
    raw = panels.panels[panel_name]
    deliberators = list(raw.get("deliberators", []))
    if not deliberators:
        raise ValueError(f"Panel {panel_name!r} has no deliberators")
    _validate_personas(deliberators, roster)
    arbiter = str(raw.get("arbiter", _default_arbiter(roster)))
    _validate_personas([arbiter], roster)
    return PanelSelection(name=panel_name, deliberators=deliberators, arbiter=arbiter, second_pass=bool(raw.get("second_pass", False)))
