from collections import deque
from dataclasses import dataclass
from nolog.detect import RuleMatch
from nolog.parse import LogEntry


@dataclass
class CandidateScore:
    service: str
    fault: str
    score: float
    evidence_ids: list[str]
    first_index: int
    first_ts: float


def _build_reverse_deps(deps: dict[str, list[str]]) -> dict[str, list[str]]:
    rev: dict[str, list[str]] = {svc: [] for svc in deps}
    for svc, targets in deps.items():
        for t in targets:
            rev.setdefault(t, []).append(svc)
    return rev


def _reachable_downstream(root: str, rev_deps: dict[str, list[str]]) -> set[str]:
    visited: set[str] = set()
    q = deque(rev_deps.get(root, []))
    while q:
        cur = q.popleft()
        if cur not in visited:
            visited.add(cur)
            for nxt in rev_deps.get(cur, []):
                q.append(nxt)
    return visited


def score_candidates(
    matches: list[RuleMatch],
    entries: list[LogEntry],
    deps: dict[str, list[str]],
    settings: dict,
) -> list[CandidateScore]:
    if not matches:
        return []

    scoring_cfg = settings.get("scoring", {})
    repeat_cap = int(scoring_cfg.get("repeat_cap", 3))
    early_bonus_max = float(scoring_cfg.get("early_bonus_max", 1.2))
    downstream_bonus = float(scoring_cfg.get("downstream_bonus", 0.5))

    failing_services = {
        e.service for e in entries if e.level in ("ERROR", "FATAL") and not e.is_unknown
    }
    rev_deps = _build_reverse_deps(deps)
    total_groups = max(1, len(entries))

    grouped_matches: dict[tuple[str, str], list[RuleMatch]] = {}
    for m in matches:
        grouped_matches.setdefault((m.blamed_service, m.fault), []).append(m)

    candidates: list[CandidateScore] = []
    for (svc, fault), m_list in grouped_matches.items():
        max_weight = max(m.weight for m in m_list)
        first_idx = min(m.first_index for m in m_list)
        first_ts = min(m.first_ts for m in m_list)
        evidence_ids: list[str] = []
        seen_ids: set[str] = set()
        for m in m_list:
            for lid in m.line_ids:
                if lid not in seen_ids:
                    seen_ids.add(lid)
                    evidence_ids.append(lid)

        capped_count = min(len(evidence_ids), repeat_cap)
        count_bonus = 0.25 * (capped_count - 1)
        early_bonus = early_bonus_max * (1.0 - (first_idx / total_groups))
        downstream_failing = len(_reachable_downstream(svc, rev_deps) & failing_services)
        dep_bonus = downstream_bonus * downstream_failing

        total_score = round(max_weight + count_bonus + early_bonus + dep_bonus, 4)
        candidates.append(
            CandidateScore(
                service=svc,
                fault=fault,
                score=total_score,
                evidence_ids=evidence_ids,
                first_index=first_idx,
                first_ts=first_ts,
            )
        )

    candidates.sort(key=lambda c: (-c.score, c.first_index, c.service, c.fault))
    return candidates


def build_chain(
    root: str,
    entries: list[LogEntry],
    deps: dict[str, list[str]],
) -> list[str]:
    rev_deps = _build_reverse_deps(deps)
    first_err_idx: dict[str, int] = {}
    for idx, e in enumerate(entries):
        if e.level in ("ERROR", "FATAL") and not e.is_unknown:
            if e.service not in first_err_idx:
                first_err_idx[e.service] = idx

    failing = set(first_err_idx.keys())
    if not failing:
        return [root]

    best_path = [root]
    queue: deque[list[str]] = deque([[root]])
    visited: set[str] = {root}
    while queue:
        path = queue.popleft()
        cur = path[-1]
        if len(path) > len(best_path):
            best_path = path
        for caller in sorted(rev_deps.get(cur, [])):
            if caller in failing and caller not in visited:
                cur_idx = first_err_idx.get(cur, -1)
                caller_idx = first_err_idx.get(caller, 0)
                if cur_idx == -1 or caller_idx >= cur_idx:
                    visited.add(caller)
                    queue.append(path + [caller])
    return best_path


def are_unrelated(svc_a: str, svc_b: str, deps: dict[str, list[str]]) -> bool:
    if svc_a == svc_b:
        return False
    rev_deps = _build_reverse_deps(deps)
    reach_a = _reachable_downstream(svc_a, rev_deps) | set(deps.get(svc_a, []))
    reach_b = _reachable_downstream(svc_b, rev_deps) | set(deps.get(svc_b, []))
    return svc_b not in reach_a and svc_a not in reach_b
