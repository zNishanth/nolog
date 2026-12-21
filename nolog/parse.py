import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone

ISO_RE = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z?)\s+"
    r"(?P<service>[a-zA-Z0-9_.-]+)\s+"
    r"(?P<level>DEBUG|INFO|WARN|WARNING|ERROR|FATAL|CRITICAL)\s+"
    r"(?P<msg>.+)$"
)

SYSLOG_RE = re.compile(
    r"^(?P<ts>[A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})\s+"
    r"(?P<service>[a-zA-Z0-9_.-]+)(?:\[\d+\])?:\s+"
    r"(?P<level>DEBUG|INFO|WARN|WARNING|ERROR|FATAL|CRITICAL):\s+"
    r"(?P<msg>.+)$"
)


@dataclass
class LogEntry:
    line_id: str
    ts: str
    ts_epoch: float
    service: str
    level: str
    msg: str
    raw: str
    is_unknown: bool = False


def _parse_ts(ts_str: str) -> float:
    if not ts_str:
        return 0.0
    try:
        cleaned = ts_str.replace("Z", "+00:00")
        return datetime.fromisoformat(cleaned).timestamp()
    except ValueError:
        pass
    try:
        dt = datetime.strptime(f"2026 {ts_str}", "%Y %b %d %H:%M:%S")
        return dt.replace(tzinfo=timezone.utc).timestamp()
    except ValueError:
        return 0.0


def _normalize_level(level: str) -> str:
    upper = level.upper()
    if upper == "WARNING":
        return "WARN"
    if upper == "CRITICAL":
        return "FATAL"
    return upper


def parse_lines(lines: list[str]) -> tuple[list[LogEntry], int]:
    entries: list[LogEntry] = []
    unknown_count = 0
    for idx, raw in enumerate(lines, start=1):
        line_id = f"L{idx:03d}"
        stripped = raw.strip()
        if not stripped:
            unknown_count += 1
            entries.append(LogEntry(line_id, "", 0.0, "UNKNOWN", "UNKNOWN", stripped, raw, True))
            continue

        if stripped.startswith("{"):
            try:
                obj = json.loads(stripped)
                ts = str(obj.get("ts", ""))
                service = str(obj.get("service", "UNKNOWN"))
                level = _normalize_level(str(obj.get("level", "UNKNOWN")))
                msg = str(obj.get("msg", ""))
                if service and msg:
                    entries.append(LogEntry(line_id, ts, _parse_ts(ts), service, level, msg, raw, False))
                    continue
            except (json.JSONDecodeError, TypeError, ValueError):
                pass

        m_iso = ISO_RE.match(stripped)
        if m_iso:
            ts = m_iso.group("ts")
            entries.append(
                LogEntry(
                    line_id,
                    ts,
                    _parse_ts(ts),
                    m_iso.group("service"),
                    _normalize_level(m_iso.group("level")),
                    m_iso.group("msg"),
                    raw,
                    False,
                )
            )
            continue

        m_sys = SYSLOG_RE.match(stripped)
        if m_sys:
            ts = m_sys.group("ts")
            entries.append(
                LogEntry(
                    line_id,
                    ts,
                    _parse_ts(ts),
                    m_sys.group("service"),
                    _normalize_level(m_sys.group("level")),
                    m_sys.group("msg"),
                    raw,
                    False,
                )
            )
            continue

        unknown_count += 1
        entries.append(LogEntry(line_id, "", 0.0, "UNKNOWN", "UNKNOWN", stripped, raw, True))

    return entries, unknown_count
