"""A small reader and writer for the parts of iCalendar (.ics) these tools use.

Google Calendar, Outlook and Apple Calendar can all export .ics files.
Repeating events are rejected rather than silently read as one event, because
a missed repeat would make a busy person look free.
"""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Event:
    title: str
    start: datetime
    end: datetime
    location: str = ""
    notes: str = ""
    all_day: bool = False


def _unescape(text):
    out, i = [], 0
    while i < len(text):
        if text[i] == "\\" and i + 1 < len(text):
            out.append("\n" if text[i + 1] in "nN" else text[i + 1])
            i += 2
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def _escape(text):
    return (text.replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\n", "\\n"))


def _parse_time(params, value, default_tz):
    """Return (datetime with a time zone, whether it was a date only)."""
    if params.get("VALUE") == "DATE" or len(value) == 8:
        day = datetime.strptime(value, "%Y%m%d")
        return day.replace(tzinfo=default_tz), True
    if value.endswith("Z"):
        return datetime.strptime(value, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc), False
    tz = ZoneInfo(params["TZID"]) if "TZID" in params else default_tz
    return datetime.strptime(value, "%Y%m%dT%H%M%S").replace(tzinfo=tz), False


def read_events(path, default_tz):
    text = Path(path).read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    lines = text.replace("\n ", "").replace("\n\t", "").split("\n")  # unfold
    events, current, nested = [], None, 0
    for line in lines:
        name, _, value = line.partition(":")
        key, *raw = name.split(";")
        key = key.upper()
        if line == "BEGIN:VEVENT":
            current, nested = {}, 0
        elif current is None:
            continue
        elif key == "BEGIN":
            nested += 1  # e.g. a VALARM reminder inside the event
        elif line == "END:VEVENT":
            events.append(_to_event(current, default_tz, path))
            current = None
        elif key == "END":
            nested -= 1
        elif nested == 0:
            params = dict(p.split("=", 1) for p in raw if "=" in p)
            current[key] = ({k.upper(): v.strip('"') for k, v in params.items()}, value)
    kept = [e for e in events if e is not None]
    return sorted(kept, key=lambda e: e.start)


def _to_event(fields, default_tz, path):
    def text(key):
        return _unescape(fields.get(key, ({}, ""))[1])

    title = text("SUMMARY") or "(no title)"
    if text("STATUS").upper() == "CANCELLED" or text("TRANSP").upper() == "TRANSPARENT":
        return None  # does not block time
    if "RRULE" in fields:
        raise ValueError(f"{path}: '{title}' repeats. Export it as single events first.")
    if "DTSTART" not in fields:
        raise ValueError(f"{path}: '{title}' has no start time.")
    start, all_day = _parse_time(*fields["DTSTART"], default_tz)
    if "DTEND" in fields:
        end, _ = _parse_time(*fields["DTEND"], default_tz)
    elif all_day:
        end = start + timedelta(days=1)
    else:
        raise ValueError(f"{path}: '{title}' has no end time.")
    return Event(title, start, end, text("LOCATION"), text("DESCRIPTION"), all_day)


def write_event(path, title, start, end, description, uid, stamp):
    """Write one tentative hold that any calendar app can import."""
    def utc(moment):
        return moment.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//EA portfolio//EN",
             "BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{utc(stamp)}",
             f"DTSTART:{utc(start)}", f"DTEND:{utc(end)}", "STATUS:TENTATIVE",
             f"SUMMARY:{_escape(title)}", f"DESCRIPTION:{_escape(description)}",
             "END:VEVENT", "END:VCALENDAR"]
    Path(path).write_text("\r\n".join(lines) + "\r\n", encoding="utf-8", newline="")


def day_bounds(day: date, tz):
    return (datetime.combine(day, time(), tz),
            datetime.combine(day + timedelta(days=1), time(), tz))
