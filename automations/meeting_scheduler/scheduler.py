"""Find meeting times that work for everyone across time zones.

Reads each person's calendar export, then writes the best options, a message
to send, and a tentative calendar hold for the top choice.
"""
import argparse
import json
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from automations.common.ics import day_bounds, read_events, write_event

HERE = Path(__file__).parent
STEP = timedelta(minutes=30)


def load_people(path):
    people = []
    for raw in json.loads(path.read_text(encoding="utf-8"))["people"]:
        tz = ZoneInfo(raw["timezone"])
        people.append({
            "name": raw["name"], "tz": tz,
            "start": time.fromisoformat(raw["work_start"]),
            "end": time.fromisoformat(raw["work_end"]),
            "busy": [(e.start, e.end) for e in read_events(path.parent / raw["calendar"], tz)],
        })
    return people


def is_free(person, start, end, buffer):
    local_start, local_end = start.astimezone(person["tz"]), end.astimezone(person["tz"])
    if local_start.weekday() >= 5 or local_start.date() != local_end.date():
        return False
    if local_start.time() < person["start"] or local_end.time() > person["end"]:
        return False
    return all(end + buffer <= s or start - buffer >= e for s, e in person["busy"])


def comfort(person, start, end):
    """Minutes between the meeting and the nearer edge of the person's day."""
    s, e = start.astimezone(person["tz"]), end.astimezone(person["tz"])
    opens = datetime.combine(s.date(), person["start"], person["tz"])
    closes = datetime.combine(s.date(), person["end"], person["tz"])
    return int(min(s - opens, closes - e).total_seconds() // 60)


def find_slots(people, first_day, days, minutes, buffer_minutes=0, limit=3):
    """Rank by who has it worst, and offer at most one option a day."""
    utc = ZoneInfo("UTC")
    length, buffer = timedelta(minutes=minutes), timedelta(minutes=buffer_minutes)
    host = people[0]["tz"]
    moment = day_bounds(first_day, host)[0].astimezone(utc)
    stop = day_bounds(first_day + timedelta(days=days - 1), host)[1].astimezone(utc)
    best = {}
    while moment + length <= stop:
        end = moment + length
        if all(is_free(p, moment, end, buffer) for p in people):
            score = min(comfort(p, moment, end) for p in people)
            day = moment.astimezone(host).date()
            if day not in best or score > best[day][0]:
                best[day] = (score, moment, end)
        moment += STEP
    return sorted(best.values(), key=lambda s: (-s[0], s[1]))[:limit]


def render(title, minutes, people, slots):
    lines = [f"# {title}: time options", ""]
    if not slots:
        return "\n".join(lines + ["No shared time found. Try a shorter meeting, a longer date range, or fewer required people.", ""])
    lines += ["| Option | " + " | ".join(p["name"] for p in people) + " |", "|---" * (len(people) + 1) + "|"]
    offers = []
    for n, (_, start, _) in enumerate(slots, 1):
        cells = [f"{start.astimezone(p['tz']):%a %d %b, %H:%M %Z}" for p in people]
        lines.append(f"| {n} | " + " | ".join(cells) + " |")
        offers.append(f"{n}. " + " / ".join(f"{c} ({p['name'].split()[0]})" for c, p in zip(cells, people)))
    names = ", ".join(p["name"].split()[0] for p in people[1:])
    return "\n".join(lines + ["", "## Message to send", "", "```text", f"Hi {names},", "",
                              f"Could one of these times work for \"{title}\" ({minutes} minutes)?", "", *offers, "",
                              "Reply with a number and I'll send the invite.", "```", ""])


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--people", type=Path, default=HERE / "sample/people.json")
    p.add_argument("--title", default="Partnership kickoff")
    p.add_argument("--from", dest="first", type=date.fromisoformat, default=date(2027, 1, 11))
    p.add_argument("--days", type=int, default=5)
    p.add_argument("--minutes", type=int, default=45)
    p.add_argument("--buffer", type=int, default=15, help="minutes kept clear around other meetings")
    p.add_argument("--out", type=Path, default=HERE / "output")
    a = p.parse_args(argv)
    if a.days < 1 or a.minutes < 1 or a.buffer < 0:
        p.error("--days and --minutes must be at least 1, and --buffer can't be negative")
    people = load_people(a.people)
    slots = find_slots(people, a.first, a.days, a.minutes, a.buffer)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "options.md").write_text(render(a.title, a.minutes, people, slots), encoding="utf-8")
    hold = a.out / "hold.ics"
    if slots:
        _, start, end = slots[0]
        write_event(hold, f"HOLD: {a.title}", start, end, "With " + ", ".join(x["name"] for x in people),
                    f"hold-{start:%Y%m%dT%H%M}@example.com", start)
    else:
        hold.unlink(missing_ok=True)  # don't leave a hold from an earlier run
    print(f"Found {len(slots)} options: {a.out / 'options.md'}")


if __name__ == "__main__":
    main()
