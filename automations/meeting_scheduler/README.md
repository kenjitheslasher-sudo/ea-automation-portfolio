# Meeting scheduler

**Problem:** Finding one time for people in several time zones takes many emails, and it is easy to get the hours wrong when clocks change.

**What it does:** Compares everyone's calendars and working hours, then offers up to three times on different days. It writes the message to send and a tentative hold for the first choice.

**Example:** For New York, Berlin and Chicago, it found [these options](output/options.md).

## Use it

```sh
python -m automations.meeting_scheduler.scheduler --people private/people.json --title "Quarterly review" --from 2027-02-01 --days 5 --minutes 60 --out private/review
```

[people.json](sample/people.json) lists each person's time zone, working hours and calendar file (`.ics`). The first person is the host.

## Design choices

- Times are ranked by whoever has it worst, so nobody always gets the early or late call.
- It keeps 15 minutes clear around other meetings. Change this with `--buffer`.
- It stops with an error if a calendar has repeating events, because missing one would show a busy person as free. Support for these is the main thing to add before using it on most real calendars.
