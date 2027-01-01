"""Pull action items out of meeting notes and draft the follow-up email.

An action is a line such as:  ACTION: Priya to send the budget by Friday
Due dates can be YYYY-MM-DD, a weekday, "today" or "tomorrow".
Actions with no owner or date are kept and flagged, never guessed.
"""
import argparse
import csv
import re
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).parent
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
ACTION = re.compile(r"^\s*(?:[-*]\s*)?ACTION:\s*(.+?)\s*$", re.I)
DECISION = re.compile(r"^\s*(?:[-*]\s*)?DECISION:\s*(.+?)\s*$", re.I)
DUE = re.compile(r"\s+by\s+(\d{4}-\d{2}-\d{2}|today|tomorrow|" + "|".join(DAYS) + r")\.?$", re.I)


def parse_due(word, meeting_day):
    word = word.lower()
    if word in ("today", "tomorrow"):
        return meeting_day + timedelta(days=word == "tomorrow")
    if word in DAYS:  # the next such day after the meeting
        return meeting_day + timedelta(days=(DAYS.index(word) - meeting_day.weekday() - 1) % 7 + 1)
    return date.fromisoformat(word)


def field(text, name):
    found = re.search(rf"^{name}:[ \t]*(.+)$", text, re.I | re.M)
    if not found:
        raise ValueError(f"The notes need a '{name}:' line.")
    return found.group(1).strip()


def parse_notes(text):
    day = date.fromisoformat(field(text, "Date"))
    people = [n.strip() for n in field(text, "Attendees").split(",") if n.strip()]
    actions, decisions = [], []
    for line in text.splitlines():
        if m := DECISION.match(line):
            decisions.append(m.group(1))
        if not (m := ACTION.match(line)):
            continue
        task, due, owner = m.group(1), None, None
        if d := DUE.search(task):
            due, task = parse_due(d.group(1), day), task[:d.start()]
        for person in people:
            if o := re.match(rf"{re.escape(person)}\s+to\s+", task, re.I):
                owner, task = person, task[o.end():]
                break
        actions.append({"owner": owner, "task": task[0].upper() + task[1:].rstrip("."), "due": due})
    return {"title": field(text, "Meeting"), "date": day, "people": people,
            "actions": actions, "decisions": decisions}


def render_email(notes, sender):
    lines = [f"Subject: Follow-up: {notes['title']}, {notes['date']:%d %b}", "",
             f"Hi {', '.join(notes['people'])},", "", "Thanks for your time. Here is what we agreed.", ""]
    if notes["decisions"]:
        lines += ["Decisions", *[f"- {d}" for d in notes["decisions"]], ""]
    lines.append("Actions")
    for a in sorted(notes["actions"], key=lambda a: a["due"] or date.max):
        due = f"{a['due']:%a %d %b}" if a["due"] else "date to confirm"
        lines.append(f"- {a['owner'] or 'Owner to confirm'}: {a['task']} ({due})")
    if not notes["actions"]:
        lines.append("- None")
    return "\n".join(lines + ["", "Please tell me if I missed anything.", "", "Best,", sender, ""])


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--notes", type=Path, default=HERE / "sample/notes.md")
    p.add_argument("--sender", default="Sam Rivera")
    p.add_argument("--out", type=Path, default=HERE / "output")
    a = p.parse_args(argv)
    notes = parse_notes(a.notes.read_text(encoding="utf-8-sig"))
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "email.txt").write_text(render_email(notes, a.sender), encoding="utf-8")
    with open(a.out / "actions.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["owner", "task", "due", "needs_attention"])
        for x in notes["actions"]:
            missing = [k for k in ("owner", "due") if not x[k]]
            w.writerow([x["owner"] or "", x["task"], x["due"] or "", "missing " + " and ".join(missing) if missing else ""])
    print(f"Found {len(notes['actions'])} actions: {a.out / 'email.txt'}")


if __name__ == "__main__":
    main()
