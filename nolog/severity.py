from nolog.parse import LogEntry


def compute_severity(
    entries: list[LogEntry],
    severity_base: str,
    settings: dict,
) -> str:
    cfg = settings.get("severity", {})
    p1_services = int(cfg.get("p1_services", 3))
    p1_rate = float(cfg.get("p1_error_rate", 0.4))
    p2_services = int(cfg.get("p2_services", 2))
    p2_rate = float(cfg.get("p2_error_rate", 0.2))
    p3_rate = float(cfg.get("p3_error_rate", 0.05))

    total = max(1, len(entries))
    errors = [e for e in entries if e.level in ("ERROR", "FATAL") and not e.is_unknown]
    error_rate = len(errors) / total
    affected_services = len({e.service for e in errors})

    mid = total // 2
    first_half_err = sum(1 for e in entries[:mid] if e.level in ("ERROR", "FATAL"))
    second_half_err = sum(1 for e in entries[mid:] if e.level in ("ERROR", "FATAL"))
    rising = second_half_err > first_half_err

    order = {"P1": 1, "P2": 2, "P3": 3, "P4": 4}
    computed = 4
    if affected_services >= p1_services or error_rate >= p1_rate:
        computed = 1
    elif affected_services >= p2_services or error_rate >= p2_rate or (rising and error_rate >= p3_rate):
        computed = 2
    elif error_rate >= p3_rate or errors:
        computed = 3

    base_rank = order.get(severity_base, 3)
    final_rank = min(base_rank, computed)
    return f"P{final_rank}"
