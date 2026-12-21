import re

EMAIL_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
TOKEN_RE = re.compile(r"(?i)(?:bearer\s+|token[=:\s]+|api[_-]?key[=:\s]+|secret[=:\s]+)[a-zA-Z0-9._-]{8,}")
PASSWORD_RE = re.compile(r"(?i)(?:password|passwd|pwd)[=:\s]+\S+")


def redact_line(line: str) -> str:
    text = EMAIL_RE.sub("[REDACTED_EMAIL]", line)
    text = IP_RE.sub("[REDACTED_IP]", text)
    text = TOKEN_RE.sub("[REDACTED_TOKEN]", text)
    text = PASSWORD_RE.sub("[REDACTED_PASSWORD]", text)
    return text


def redact_lines(lines: list[str]) -> list[str]:
    return [redact_line(line) for line in lines]
