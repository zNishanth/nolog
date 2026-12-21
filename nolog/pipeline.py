from pathlib import Path
import yaml
from nolog.confidence import decide_status
from nolog.detect import load_rules, load_services, match_rules
from nolog.parse import LogEntry, parse_lines
from nolog.redact import redact_lines
from nolog.rootcause import are_unrelated, build_chain, score_candidates
from nolog.runbook import get_runbook
from nolog.severity import compute_severity
from nolog.warnings import detect_warnings
from nolog.window import group_repeats


def load_settings(settings_path: Path) -> dict:
    with settings_path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _build_summary(
    status: str,
    root: str,
    fault: str,
    evidence_entries: list[LogEntry],
    chain: list[str],
) -> str:
    if status == "NO_INCIDENT":
        return "No fault signatures were detected at ERROR level or above. All observed services appear healthy."
    if status == "UNCERTAIN":
        sample_msg = evidence_entries[0].msg if evidence_entries else "unrecognized log patterns"
        return (
            f"Log analysis is uncertain due to low confidence or unmatched errors such as '{sample_msg[:80]}'. "
            "Manual inspection of the flagged lines is recommended."
        )
    ev_msg = evidence_entries[0].msg[:80] if evidence_entries else fault
    chain_text = " -> ".join(chain) if len(chain) > 1 else root
    return (
        f"Service '{root}' experienced '{fault}' evidenced by '{ev_msg}'. "
        f"The failure propagated along {chain_text}."
    )


def _run_core(
    entries: list[LogEntry],
    unknown_count: int,
    rules: dict,
    deps: dict,
    settings: dict,
) -> dict:
    grouped = group_repeats(entries)
    matches = match_rules(grouped, rules, deps)
    candidates = score_candidates(matches, entries, deps, settings)
    status, confidence = decide_status(candidates, entries, settings)

    valid_ids = {e.line_id for e in entries}
    warnings = detect_warnings(entries)

    if status == "NO_INCIDENT":
        return {
            "status": "NO_INCIDENT",
            "root": "none",
            "fault": "NO_INCIDENT",
            "secondary_fault": None,
            "chain": [],
            "evidence": [],
            "confidence": confidence,
            "severity": "P4",
            "summary": _build_summary("NO_INCIDENT", "none", "NO_INCIDENT", [], []),
            "fix": [],
            "candidates": [],
            "warnings": warnings,
            "unknown_count": unknown_count,
            "evidence_weak": False,
        }

    if status == "UNCERTAIN":
        unusual = [e for e in entries if e.level in ("ERROR", "FATAL") or e.is_unknown][:5]
        ev_ids = [e.line_id for e in unusual if e.line_id in valid_ids]
        return {
            "status": "UNCERTAIN",
            "root": "unknown",
            "fault": "UNCERTAIN",
            "secondary_fault": None,
            "chain": [],
            "evidence": ev_ids,
            "confidence": confidence,
            "severity": compute_severity(entries, "P3", settings),
            "summary": _build_summary("UNCERTAIN", "unknown", "UNCERTAIN", unusual, []),
            "fix": [],
            "candidates": [
                {"service": c.service, "fault": c.fault, "score": c.score}
                for c in candidates[:3]
            ],
            "warnings": warnings,
            "unknown_count": unknown_count,
            "evidence_weak": False,
        }

    top = candidates[0]
    ev_ids = [lid for lid in top.evidence_ids if lid in valid_ids][:5]
    ev_entries = [e for e in entries if e.line_id in set(ev_ids)]
    chain = build_chain(top.service, entries, deps)
    rule = rules.get(top.fault)
    sev_base = rule.severity_base if rule else "P3"
    severity = compute_severity(entries, sev_base, settings)
    runbook = get_runbook(top.fault, rules)

    double_min = float(settings.get("scoring", {}).get("double_fault_min_score", 2.0))
    secondary = None
    for cand in candidates[1:]:
        if cand.score >= double_min and are_unrelated(top.service, cand.service, deps):
            secondary = {"service": cand.service, "fault": cand.fault, "score": cand.score}
            break

    return {
        "status": "INCIDENT",
        "root": top.service,
        "fault": top.fault,
        "secondary_fault": secondary,
        "chain": chain,
        "evidence": ev_ids,
        "confidence": confidence,
        "severity": severity,
        "summary": _build_summary("INCIDENT", top.service, top.fault, ev_entries, chain),
        "fix": runbook["fix"],
        "runbook": runbook,
        "candidates": [
            {"service": c.service, "fault": c.fault, "score": c.score}
            for c in candidates[:3]
        ],
        "warnings": warnings,
        "unknown_count": unknown_count,
        "evidence_weak": False,
    }


def analyze_logs(
    raw_text: str,
    config_dir: Path = Path("config"),
    rules_dir: Path = Path("rules"),
    check_evidence: bool = True,
) -> dict:
    raw_lines = raw_text.splitlines()
    redacted = redact_lines(raw_lines)
    entries, unknown_count = parse_lines(redacted)
    rules = load_rules(rules_dir)
    deps = load_services(config_dir / "services.yaml")
    settings = load_settings(config_dir / "settings.yaml")

    result = _run_core(entries, unknown_count, rules, deps, settings)

    if check_evidence and result["status"] == "INCIDENT" and result["evidence"]:
        ev_set = set(result["evidence"])
        filtered = [e for e in entries if e.line_id not in ev_set]
        rerun = _run_core(filtered, unknown_count, rules, deps, settings)
        if rerun["root"] == result["root"] and rerun["fault"] == result["fault"]:
            result["evidence_weak"] = True

    result["lines"] = [
        {
            "line_id": e.line_id,
            "ts": e.ts,
            "service": e.service,
            "level": e.level,
            "msg": e.msg,
            "is_unknown": e.is_unknown,
        }
        for e in entries
    ]
    return result
