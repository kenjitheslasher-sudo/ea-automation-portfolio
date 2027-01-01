"""Turn a calendar and a task list into a one-page brief for the day."""
import argparse
import csv
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from automations.common.ics import day_bounds, read_events

HERE = Path(__file__).parent
ONLINE = ("http", "zoom", "google meet", "teams", "phone")


def in_person(event):
    return bool(event.location) and not event.location.lower().startswith(ONLINE)


def find_issues(events):
    """Spot overlaps, and meetings in two places with no time to travel."""
    issues = []
    for i, a in enumerate(events):
        for b in events[i + 1:]:
            if b.start < a.end:
                issues.append(f"**Conflict:** {a.title} overlaps {b.title}.")
            elif b.start - a.end < timedelta(minutes=30) and in_person(a) and in_person(b) and a.location != b.location:
                gap = int((b.start - a.end).total_seconds() // 60)
                issues.append(f"**Travel:** {gap} minutes to get from {a.location} to {b.location}.")
    return issues


def focus_blocks(events, day, tz, opens=time(9), closes=time(18), minimum=60):
    cursor, end = datetime.combine(day, opens, tz), datetime.combine(day, closes, tz)
    blocks = []
    for e in events:
        if min(e.start, end) - cursor >= timedelta(minutes=minimum):
            blocks.append((cursor, min(e.start, end)))
        cursor = max(cursor, e.end)
    if end - cursor >= timedelta(minutes=minimum):
        blocks.append((cursor, end))
    return blocks


def build_brief(name, day, tz, events, tasks):
    low, high = day_bounds(day, tz)
    today = [e for e in events if e.start < high and e.end > low]
    timed = [e for e in today if not e.all_day]
    open_tasks = [t for t in tasks if t["status"].strip().lower() != "done"]
    due = lambda t: date.fromisoformat(t["due"])
    overdue = sorted((t for t in open_tasks if t["due"] and due(t) < day), key=due)
    due_today = [t for t in open_tasks if t["due"] and due(t) == day]
    clock = lambda m: f"{m.astimezone(tz):%H:%M}"

    lines = [f"# Daily brief for {name}", f"{day:%A %d %B %Y}", ""]
    for e in today:
        if e.all_day:
            lines += [f"All day: {e.title}", ""]
    issues = find_issues(timed)
    if issues:
        lines += ["## Needs attention", "", *[f"- {i}" for i in issues], ""]
    lines += ["## Schedule", ""]
    for e in timed:
        where = f" ({e.location})" if e.location else ""
        lines.append(f"- **{clock(e.start)}–{clock(e.end)}** {e.title}{where}")
        if e.notes:
            lines.append("  - Prep: " + e.notes.replace("\n", " "))
    if not timed:
        lines.append("- No meetings")
    blocks = focus_blocks(timed, day, tz)
    lines += ["", "## Focus time", ""]
    lines += [f"- {clock(s)}–{clock(e)}" for s, e in blocks] or ["- None of an hour or more"]
    lines += ["", "## Tasks", ""]
    lines += [f"- Overdue since {due(t):%d %b}: {t['task']} ({t['owner']})" for t in overdue]
    lines += [f"- Due today: {t['task']} ({t['owner']})" for t in due_today]
    if not overdue and not due_today:
        lines.append("- Nothing due")
    return "\n".join(lines) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--name", default="Maya Torres")
    p.add_argument("--date", type=date.fromisoformat, default=date(2027, 1, 12))
    p.add_argument("--timezone", type=ZoneInfo, default=ZoneInfo("America/New_York"))
    p.add_argument("--calendar", type=Path, default=HERE / "sample/calendar.ics")
    p.add_argument("--tasks", type=Path, default=HERE / "sample/tasks.csv")
    p.add_argument("--out", type=Path, default=HERE / "output/brief.md")
    a = p.parse_args(argv)
    with open(a.tasks, newline="", encoding="utf-8-sig") as f:
        tasks = list(csv.DictReader(f))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(build_brief(a.name, a.date, a.timezone, read_events(a.calendar, a.timezone), tasks), encoding="utf-8")
    print(f"Wrote the brief: {a.out}")


if __name__ == "__main__":
    main()
