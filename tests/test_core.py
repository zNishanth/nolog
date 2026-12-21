from pathlib import Path
from nolog.parse import parse_lines
from nolog.pipeline import analyze_logs
from nolog.redact import redact_line


def test_redact_sensitive_fields():
    line = "user alice@example.com ip 192.168.1.10 token=abcdefgh1234 password=secretpass"
    out = redact_line(line)
    assert "alice@example.com" not in out
    assert "192.168.1.10" not in out
    assert "abcdefgh1234" not in out
    assert "secretpass" not in out


def test_parse_mixed_formats_and_bad_line():
    lines = [
        "2026-12-21T10:15:02Z api ERROR connection refused to db",
        '{"ts":"2026-12-21T10:15:03Z","service":"auth","level":"WARN","msg":"slow token"}',
        "Dec 21 10:15:04 gateway[812]: ERROR: upstream failed",
        "not a valid log line at all",
    ]
    entries, unknown = parse_lines(lines)
    assert len(entries) == 4
    assert unknown == 1
    assert entries[0].line_id == "L001"
    assert entries[1].service == "auth"
    assert entries[2].service == "gateway"
    assert entries[3].is_unknown is True


def test_pipeline_pool_exhausted():
    log = "\n".join(
        [
            "2026-12-21T10:15:00Z db INFO ready",
            "2026-12-21T10:15:02Z api ERROR connection pool exhausted",
            "2026-12-21T10:15:03Z api ERROR timeout waiting for idle connection",
            "2026-12-21T10:15:04Z gateway ERROR upstream 502",
        ]
    )
    res = analyze_logs(log, config_dir=Path("config"), rules_dir=Path("rules"))
    assert res["status"] == "INCIDENT"
    assert res["root"] == "db"
    assert res["fault"] == "pool_exhausted"
    assert res["chain"] == ["db", "api", "gateway"]
    assert "L002" in res["evidence"]


def test_pipeline_healthy_no_incident():
    log = "\n".join(
        [
            "2026-12-21T10:15:00Z db INFO query ok",
            "2026-12-21T10:15:01Z api INFO request 200",
        ]
    )
    res = analyze_logs(log, config_dir=Path("config"), rules_dir=Path("rules"))
    assert res["status"] == "NO_INCIDENT"
    assert res["fault"] == "NO_INCIDENT"
