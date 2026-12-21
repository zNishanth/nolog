from dataclasses import dataclass
from nolog.parse import LogEntry
from nolog.templates import to_template


@dataclass
class GroupedEntry:
    entry: LogEntry
    template: str
    count: int
    line_ids: list[str]


def group_repeats(entries: list[LogEntry]) -> list[GroupedEntry]:
    grouped: list[GroupedEntry] = []
    for entry in entries:
        tmpl = to_template(entry.msg)
        if (
            grouped
            and grouped[-1].entry.service == entry.service
            and grouped[-1].entry.level == entry.level
            and grouped[-1].template == tmpl
        ):
            grouped[-1].count += 1
            grouped[-1].line_ids.append(entry.line_id)
        else:
            grouped.append(GroupedEntry(entry=entry, template=tmpl, count=1, line_ids=[entry.line_id]))
    return grouped
