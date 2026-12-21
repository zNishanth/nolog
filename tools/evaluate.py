import argparse
import json
from pathlib import Path
from nolog.parse import parse_lines
from nolog.pipeline import analyze_logs


def _first_error_baseline(raw_text: str) -> str:
    entries, _ = parse_lines(raw_text.splitlines())
    for e in entries:
        if e.level in ("ERROR", "FATAL") and not e.is_unknown:
            return e.service
    return "none"


def evaluate(manifest_path: Path) -> dict:
    cases = json.loads(manifest_path.read_text(encoding="utf-8"))
    total = len(cases)
    root_ok = 0
    fault_ok = 0
    base_ok = 0
    false_alarms = 0
    healthy_total = 0
    uncertain_count = 0
    f1_sum = 0.0

    for c in cases:
        raw = Path(c["file"]).read_text(encoding="utf-8")
        res = analyze_logs(raw)
        if res["root"] == c["root"]:
            root_ok += 1
        if res["fault"] == c["fault"]:
            fault_ok += 1
        if _first_error_baseline(raw) == c["root"]:
            base_ok += 1
        if c["fault"] == "NO_INCIDENT":
            healthy_total += 1
            if res["status"] != "NO_INCIDENT":
                false_alarms += 1
        if res["status"] == "UNCERTAIN":
            uncertain_count += 1

        pred_ev = set(res.get("evidence", []))
        true_ev = set(c.get("evidence", []))
        if not pred_ev and not true_ev:
            f1_sum += 1.0
        elif pred_ev and true_ev:
            tp = len(pred_ev & true_ev)
            prec = tp / len(pred_ev)
            rec = tp / len(true_ev)
            f1_sum += (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0

    return {
        "total": total,
        "root_accuracy": round(root_ok / max(1, total), 3),
        "baseline_root_accuracy": round(base_ok / max(1, total), 3),
        "fault_accuracy": round(fault_ok / max(1, total), 3),
        "evidence_f1": round(f1_sum / max(1, total), 3),
        "false_alarm_rate": round(false_alarms / max(1, healthy_total), 3),
        "uncertain_rate": round(uncertain_count / max(1, total), 3),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", default="samples/generated/manifest.json")
    args = parser.parse_args()
    metrics = evaluate(Path(args.manifest))
    print(json.dumps(metrics, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
