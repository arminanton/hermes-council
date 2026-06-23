from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from .paths import get_paths
from .yamlutil import deep_merge, parse_yaml_subset

VALID_MODES = {"replace", "append", "prepend"}


@dataclass(frozen=True)
class PolicyRule:
    scope: str
    mode: str
    force: bool = False
    reason: str = ""
    when: str = ""
    source: str = ""
    order: int = 0

    @property
    def specificity(self) -> int:
        if self.scope == "*":
            return 0
        return len([p for p in self.scope.strip("/").split("/") if p])


@dataclass(frozen=True)
class ResourceReport:
    rel_path: str
    mode: str
    source_path: str
    workspace_path: str
    source_exists: bool
    workspace_exists: bool
    forced: bool
    warnings: list[str]
    policy_summary: list[dict[str, Any]]


def parse_custom_policy(path: Path) -> list[PolicyRule]:
    if not path.exists():
        return []
    rules: list[PolicyRule] = []
    for order, raw in enumerate(path.read_text(encoding="utf-8").splitlines()):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith(":"):
            line = "*" + line
        force = line.startswith("force ")
        if force:
            line = line[len("force "):].strip()
        if ":" not in line:
            raise ValueError(f"Invalid .custom rule in {path}: {raw!r}")
        scope, rest = line.split(":", 1)
        scope = scope.strip() or "*"
        parts = rest.strip().split()
        if not parts:
            raise ValueError(f"Missing mode in .custom rule: {raw!r}")
        mode = parts[0].strip()
        if mode not in VALID_MODES:
            raise ValueError(f"Invalid .custom mode {mode!r} in {path}: {raw!r}")
        attrs = " ".join(parts[1:])
        reason = ""
        when = ""
        m = re.search(r'when=([^\s]+)', attrs)
        if m:
            when = m.group(1)
        m = re.search(r'reason=("[^"]*"|\'[^\']*\'|[^\s]+)', attrs)
        if m:
            reason = m.group(1).strip('"\'')
        if force and not reason:
            raise ValueError(f"Forced .custom override requires reason in {path}: {raw!r}")
        rules.append(PolicyRule(scope=scope, mode=mode, force=force, reason=reason, when=when, source=str(path), order=order))
    return rules


def _matches(scope: str, rel_path: str) -> bool:
    scope = scope.strip("/")
    rel_path = rel_path.strip("/")
    return scope == "*" or rel_path == scope or rel_path.startswith(scope + "/")


def _condition_matches(condition: str, workspace_schema: str = "", source_version: str = "") -> bool:
    if not condition:
        return True
    context = {"workspace_schema": workspace_schema, "source_version": source_version}
    m = re.match(r'(workspace_schema|source_version)(<=|>=|<|>|==)([A-Za-z0-9_.-]+)$', condition)
    if not m:
        return False
    key, op, target = m.groups()
    current = context.get(key, "")
    def norm(v: str):
        try:
            return tuple(int(p) for p in re.findall(r"\d+", v) or [0])
        except Exception:
            return (0,)
    left = norm(current)
    right = norm(target)
    return {
        "<": left < right,
        "<=": left <= right,
        ">": left > right,
        ">=": left >= right,
        "==": left == right,
    }[op]


def _winning_rule(rules: Iterable[PolicyRule], rel_path: str) -> PolicyRule | None:
    matches = [r for r in rules if not r.force and _matches(r.scope, rel_path)]
    if not matches:
        return None
    return sorted(matches, key=lambda r: (r.specificity, r.order))[-1]


def _policy_summary(rules: list[PolicyRule]) -> list[dict[str, Any]]:
    return [
        {"scope": r.scope, "mode": r.mode, "force": r.force, "reason": r.reason, "when": r.when, "source": r.source}
        for r in rules
    ]


def resolve_resource_report(rel_path: str, *, workspace_schema: str = "", source_version: str = "") -> ResourceReport:
    paths = get_paths()
    rel_path = rel_path.strip("/")
    source_path = paths.defaults / rel_path
    workspace_path = paths.workspace / rel_path
    source_rules = parse_custom_policy(paths.src / ".custom")
    workspace_rules = parse_custom_policy(paths.workspace / ".custom")

    mode = "replace"
    src_rule = _winning_rule(source_rules, rel_path)
    if src_rule:
        mode = src_rule.mode
    ws_rule = _winning_rule(workspace_rules, rel_path)
    if ws_rule:
        mode = ws_rule.mode

    warnings: list[str] = []
    forced = False
    forced_candidates = [
        r for r in source_rules
        if r.force and _matches(r.scope, rel_path) and _condition_matches(r.when, workspace_schema=workspace_schema, source_version=source_version)
    ]
    if forced_candidates:
        rule = sorted(forced_candidates, key=lambda r: (r.specificity, r.order))[-1]
        forced = True
        mode = rule.mode
        warnings.append(
            f"Maintainer override forced {rel_path} to {mode}: {rule.reason}; "
            f"when={rule.when or 'always'} source_version={source_version or 'unknown'} "
            f"workspace_schema={workspace_schema or 'unknown'} remediation=review or migrate workspace customization"
        )

    return ResourceReport(
        rel_path=rel_path,
        mode=mode,
        source_path=str(source_path),
        workspace_path=str(workspace_path),
        source_exists=source_path.exists(),
        workspace_exists=workspace_path.exists(),
        forced=forced,
        warnings=warnings,
        policy_summary=_policy_summary(source_rules + workspace_rules),
    )


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def load_effective_resource(rel_path: str, *, workspace_schema: str = "", source_version: str = "") -> str:
    report = resolve_resource_report(rel_path, workspace_schema=workspace_schema, source_version=source_version)
    source_path = Path(report.source_path)
    workspace_path = Path(report.workspace_path)
    if report.mode == "replace":
        return _read(workspace_path if workspace_path.exists() else source_path)
    if report.mode == "append":
        if source_path.exists() and workspace_path.exists():
            return _read(source_path) + f"\n--- workspace overlay: {report.rel_path} ---\n" + _read(workspace_path)
        return _read(source_path if source_path.exists() else workspace_path)
    if report.mode == "prepend":
        if source_path.exists() and workspace_path.exists():
            return _read(workspace_path) + f"\n--- source default: {report.rel_path} ---\n" + _read(source_path)
        return _read(workspace_path if workspace_path.exists() else source_path)
    raise ValueError(f"Unsupported resource mode: {report.mode}")


def load_effective_yaml(rel_path: str, *, workspace_schema: str = "", source_version: str = "") -> dict[str, Any]:
    report = resolve_resource_report(rel_path, workspace_schema=workspace_schema, source_version=source_version)
    source_path = Path(report.source_path)
    workspace_path = Path(report.workspace_path)
    source = parse_yaml_subset(_read(source_path)) if source_path.exists() else {}
    workspace = parse_yaml_subset(_read(workspace_path)) if workspace_path.exists() else {}
    if report.mode == "replace":
        return workspace if workspace_path.exists() else source
    if report.mode == "append":
        return deep_merge(source, workspace)
    if report.mode == "prepend":
        return deep_merge(workspace, source)
    raise ValueError(f"Unsupported resource mode: {report.mode}")
