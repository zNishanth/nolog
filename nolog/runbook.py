from nolog.detect import FaultRule


def get_runbook(fault: str, rules: dict[str, FaultRule]) -> dict:
    rule = rules.get(fault)
    if not rule:
        return {"checks": [], "fix": [], "rollback": "", "recovery_check": ""}
    return {
        "checks": list(rule.checks),
        "fix": list(rule.fix),
        "rollback": rule.rollback,
        "recovery_check": rule.recovery_check,
    }
