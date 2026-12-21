from nolog.parse import LogEntry
from nolog.rootcause import CandidateScore


def compute_confidence(top_score: float, second_score: float, settings: dict) -> float:
    cfg = settings.get("confidence", {})
    score_w = float(cfg.get("score_weight", 0.4))
    margin_w = float(cfg.get("margin_weight", 0.6))
    max_norm = float(cfg.get("max_score_norm", 6.0))

    norm_score = min(1.0, max(0.0, top_score / max_norm))
    margin = max(0.0, top_score - second_score)
    norm_margin = min(1.0, margin / max(0.1, top_score))
    return round(score_w * norm_score + margin_w * norm_margin, 3)


def decide_status(
    candidates: list[CandidateScore],
    entries: list[LogEntry],
    settings: dict,
) -> tuple[str, float]:
    decisions_cfg = settings.get("decisions", {})
    scoring_cfg = settings.get("scoring", {})
    abnormal_rate = float(decisions_cfg.get("abnormal_error_rate", 0.15))
    min_score = float(scoring_cfg.get("min_score_threshold", 1.5))
    min_margin = float(scoring_cfg.get("min_margin_threshold", 0.4))

    total = max(1, len(entries))
    error_lines = [e for e in entries if e.level in ("ERROR", "FATAL") and not e.is_unknown]
    error_rate = len(error_lines) / total

    if not candidates:
        if not error_lines and error_rate < abnormal_rate:
            return "NO_INCIDENT", 1.0
        return "UNCERTAIN", 0.0

    top = candidates[0]
    second_score = candidates[1].score if len(candidates) > 1 else 0.0
    margin = top.score - second_score
    conf = compute_confidence(top.score, second_score, settings)

    if top.score < min_score:
        return "UNCERTAIN", conf
    if len(candidates) > 1 and margin < min_margin and top.service != candidates[1].service:
        return "UNCERTAIN", conf

    return "INCIDENT", conf
