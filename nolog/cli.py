import argparse
import sys
import time
from pathlib import Path
import uvicorn
from nolog.parse import parse_lines
from nolog.pipeline import analyze_logs, load_settings
from nolog.redact import redact_lines
from nolog.report import format_text_report
from nolog.store import save_baseline


def cmd_analyze(args: argparse.Namespace) -> int:
    path = Path(args.file)
    if not path.exists():
        print(f"File not found: {path}", file=sys.stderr)
        return 1
    text = path.read_text(encoding="utf-8", errors="replace")
    result = analyze_logs(
        text,
        config_dir=Path(args.config_dir),
        rules_dir=Path(args.rules_dir),
    )
    print(format_text_report(result))
    return 0


def cmd_baseline(args: argparse.Namespace) -> int:
    path = Path(args.file)
    if not path.exists():
        print(f"File not found: {path}", file=sys.stderr)
        return 1
    settings = load_settings(Path(args.config_dir) / "settings.yaml")
    db_path = Path(settings.get("storage", {}).get("db_path", "nolog.db"))
    lines = redact_lines(path.read_text(encoding="utf-8", errors="replace").splitlines())
    entries, _ = parse_lines(lines)
    msgs = [e.msg for e in entries if not e.is_unknown]
    count = save_baseline(db_path, msgs)
    print(f"Saved {count} baseline templates to {db_path}")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    settings = load_settings(Path(args.config_dir) / "settings.yaml")
    api_cfg = settings.get("api", {})
    host = api_cfg.get("host", "127.0.0.1")
    port = int(api_cfg.get("port", 8000))
    uvicorn.run("nolog.api:app", host=host, port=port, reload=False)
    return 0


def cmd_watch(args: argparse.Namespace) -> int:
    path = Path(args.file)
    if not path.exists():
        print(f"File not found: {path}", file=sys.stderr)
        return 1
    last_key = None
    with path.open("r", encoding="utf-8", errors="replace") as f:
        f.seek(0, 2)
        buffer: list[str] = []
        while True:
            line = f.readline()
            if line:
                buffer.append(line.rstrip("\n"))
                if len(buffer) >= 10:
                    result = analyze_logs(
                        "\n".join(buffer[-100:]),
                        config_dir=Path(args.config_dir),
                        rules_dir=Path(args.rules_dir),
                    )
                    key = (result["root"], result["fault"])
                    if result["status"] == "INCIDENT" and key != last_key:
                        last_key = key
                        print(format_text_report(result))
                        print("-" * 40)
            else:
                time.sleep(0.5)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="nolog")
    parser.add_argument("--config-dir", default="config")
    parser.add_argument("--rules-dir", default="rules")
    sub = parser.add_subparsers(dest="command", required=True)

    p_analyze = sub.add_parser("analyze")
    p_analyze.add_argument("file")
    p_analyze.set_defaults(func=cmd_analyze)

    p_baseline = sub.add_parser("baseline")
    p_baseline.add_argument("file")
    p_baseline.set_defaults(func=cmd_baseline)

    p_serve = sub.add_parser("serve")
    p_serve.set_defaults(func=cmd_serve)

    p_watch = sub.add_parser("watch")
    p_watch.add_argument("file")
    p_watch.set_defaults(func=cmd_watch)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
