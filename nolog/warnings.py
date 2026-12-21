import re
from nolog.parse import LogEntry

POOL_RE = re.compile(r"pool\s+usage\s+(\d+)%", re.IGNORECASE)
DISK_RE = re.compile(r"disk\s+usage\s+(\d+)%", re.IGNORECASE)
LATENCY_RE = re.compile(r"(\d+)\s*ms", re.IGNORECASE)
CERT_RE = re.compile(r"cert(?:ificate)?\s+expires?\s+in\s+(\d+)\s+days?", re.IGNORECASE)


def detect_warnings(entries: list[LogEntry]) -> list[str]:
    warnings: list[str] = []
    pool_vals = [int(m.group(1)) for e in entries if (m := POOL_RE.search(e.msg))]
    if len(pool_vals) >= 2 and pool_vals[-1] > pool_vals[0] and pool_vals[-1] >= 75:
        warnings.append(f"Rising pool usage ({pool_vals[0]}% -> {pool_vals[-1]}%)")

    disk_vals = [int(m.group(1)) for e in entries if (m := DISK_RE.search(e.msg))]
    if len(disk_vals) >= 2 and disk_vals[-1] > disk_vals[0] and disk_vals[-1] >= 75:
        warnings.append(f"Rising disk usage ({disk_vals[0]}% -> {disk_vals[-1]}%)")

    lat_vals = [int(m.group(1)) for e in entries if (m := LATENCY_RE.search(e.msg))]
    if len(lat_vals) >= 2 and lat_vals[-1] > lat_vals[0] * 1.5 and lat_vals[-1] >= 200:
        warnings.append(f"Latency drift ({lat_vals[0]}ms -> {lat_vals[-1]}ms)")

    retries = sum(1 for e in entries if "retry" in e.msg.lower() or "retrying" in e.msg.lower())
    if retries >= 3:
        warnings.append(f"Elevated retries detected ({retries} occurrences)")

    restarts = sum(1 for e in entries if "restart" in e.msg.lower())
    if restarts >= 2:
        warnings.append(f"Repeated restarts detected ({restarts} occurrences)")

    for e in entries:
        m = CERT_RE.search(e.msg)
        if m and int(m.group(1)) <= 14:
            warnings.append(f"Certificate expiring in {m.group(1)} days ({e.service})")

    return warnings
