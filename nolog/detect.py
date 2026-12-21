import re
from dataclasses import dataclass
from pathlib import Path
import yaml
from nolog.window import GroupedEntry


@dataclass
class RulePattern:
    regex: re.Pattern[str]
    weight: float


@dataclass
class FaultRule:
    fault: str
    blame: str
    severity_base: str
    patterns: list[RulePattern]
    checks: list[str]
    fix: list[str]
    rollback: str
    recovery_check: str


@dataclass
class RuleMatch:
    fault: str
    blamed_service: str
    logging_service: str
    weight: float
    line_ids: list[str]
    first_index: int
    first_ts: float
    level: str
    msg: str


def load_rules(rules_dir: Path) -> dict[str, FaultRule]:
    rules: dict[str, FaultRule] = {}
    for path in sorted(rules_dir.glob("*.yaml")):
        with path.open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        patterns = [
            RulePattern(regex=re.compile(p["regex"], re.IGNORECASE), weight=float(p["weight"]))
            for p in data.get("patterns", [])
        ]
        fault = data["fault"]
        rules[fault] = FaultRule(
            fault=fault,
            blame=data.get("blame", "self"),
            severity_base=data.get("severity_base", "P3"),
            patterns=patterns,
            checks=data.get("checks", []),
            fix=data.get("fix", []),
            rollback=data.get("rollback", ""),
            recovery_check=data.get("recovery_check", ""),
        )
    return rules


def load_services(services_path: Path) -> dict[str, list[str]]:
    with services_path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    raw = data.get("services", {})
    return {svc: list(info.get("depends_on", [])) for svc, info in raw.items()}


def _resolve_target(logging_service: str, msg: str, deps: dict[str, list[str]]) -> str:
    msg_lower = msg.lower()
    svc_deps = deps.get(logging_service, [])
    for dep in svc_deps:
        if dep.lower() in msg_lower:
            return dep
    if "db" in svc_deps and any(k in msg_lower for k in ("database", "postgres", "sqlite", "sql", "pool", "query")):
        return "db"
    if "cache" in svc_deps and any(k in msg_lower for k in ("redis", "cache")):
        return "cache"
    return svc_deps[0] if svc_deps else logging_service


def match_rules(
    grouped: list[GroupedEntry],
    rules: dict[str, FaultRule],
    deps: dict[str, list[str]],
) -> list[RuleMatch]:
    matches: list[RuleMatch] = []
    for idx, g in enumerate(grouped):
        if g.entry.is_unknown:
            continue
        for rule in rules.values():
            best_weight = 0.0
            for pat in rule.patterns:
                if pat.regex.search(g.entry.msg):
                    if pat.weight > best_weight:
                        best_weight = pat.weight
            if best_weight > 0.0:
                blamed = (
                    _resolve_target(g.entry.service, g.entry.msg, deps)
                    if rule.blame == "target"
                    else g.entry.service
                )
                matches.append(
                    RuleMatch(
                        fault=rule.fault,
                        blamed_service=blamed,
                        logging_service=g.entry.service,
                        weight=best_weight,
                        line_ids=list(g.line_ids),
                        first_index=idx,
                        first_ts=g.entry.ts_epoch,
                        level=g.entry.level,
                        msg=g.entry.msg,
                    )
                )
    return matches
