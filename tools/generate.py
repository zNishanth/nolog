import argparse
import json
import random
from pathlib import Path

FAULT_TEMPLATES = {
    "db_down": ("api", "db", "connection refused to db"),
    "pool_exhausted": ("api", "db", "connection pool exhausted"),
    "slow_query": ("api", "db", "slow query took 1450 ms"),
    "disk_full": ("worker", "worker", "no space left on device"),
    "oom_kill": ("worker", "worker", "out of memory killed process"),
    "cpu_hog": ("api", "api", "cpu usage 98% event loop blocked"),
    "net_partition": ("auth", "auth", "network is unreachable"),
    "dns_failure": ("gateway", "gateway", "could not resolve host"),
    "bad_config": ("auth", "auth", "missing required env var"),
    "cert_expired": ("gateway", "gateway", "certificate has expired"),
    "cache_down": ("api", "cache", "redis connection refused"),
    "queue_backlog": ("worker", "worker", "queue depth exceeded limit"),
    "crash_loop": ("worker", "worker", "process exited with code 1"),
    "rate_limit_storm": ("gateway", "gateway", "too many requests 429"),
}


def generate_dataset(out_dir: Path, seed: int = 42) -> list[dict]:
    rng = random.Random(seed)
    out_dir.mkdir(parents=True, exist_ok=True)
    cases: list[dict] = []

    for fault, (logger, root, msg) in FAULT_TEMPLATES.items():
        lines = [
            f"2026-12-21T10:00:00Z {root} INFO service running",
            f"2026-12-21T10:00:02Z {logger} ERROR {msg}",
            f"2026-12-21T10:00:03Z {logger} ERROR {msg}",
        ]
        if logger != "gateway":
            lines.append("2026-12-21T10:00:04Z gateway ERROR upstream 502")
        path = out_dir / f"{fault}.log"
        path.write_text("\n".join(lines), encoding="utf-8")
        cases.append({"file": str(path), "root": root, "fault": fault, "evidence": ["L002", "L003"]})

    healthy_lines = [
        "2026-12-21T10:00:00Z db INFO query ok",
        "2026-12-21T10:00:01Z api INFO request 200",
        "2026-12-21T10:00:02Z gateway WARN slow client",
    ]
    h_path = out_dir / "healthy.log"
    h_path.write_text("\n".join(healthy_lines), encoding="utf-8")
    cases.append({"file": str(h_path), "root": "none", "fault": "NO_INCIDENT", "evidence": []})

    unk_lines = [
        "2026-12-21T10:00:00Z api ERROR bizarre quantum flux failure",
        "2026-12-21T10:00:01Z gateway ERROR upstream 502",
    ]
    u_path = out_dir / "unknown.log"
    u_path.write_text("\n".join(unk_lines), encoding="utf-8")
    cases.append({"file": str(u_path), "root": "unknown", "fault": "UNCERTAIN", "evidence": ["L001"]})

    manifest = out_dir / "manifest.json"
    manifest.write_text(json.dumps(cases, indent=2), encoding="utf-8")
    return cases


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="samples/generated")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    cases = generate_dataset(Path(args.out), seed=args.seed)
    print(f"Generated {len(cases)} cases in {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
