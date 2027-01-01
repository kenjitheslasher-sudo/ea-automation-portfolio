# Daily brief

**Problem:** Preparing an executive for the day means checking the calendar, the notes and the task list, and clashes are easy to miss.

**What it does:** Writes a one-page brief with the schedule, preparation notes, focus time and tasks due. Problems go at the top: overlapping meetings, and less than 30 minutes to travel between places.

**Example:** [This brief](output/brief.md) catches a double booking and a tight trip across town.

## Use it

```sh
python -m automations.daily_brief.brief --name "Alex" --date 2027-02-01 --timezone Europe/London --calendar private/calendar.ics --tasks private/tasks.csv --out private/brief.md
```

The task file needs the columns `task`, `owner`, `due` (YYYY-MM-DD) and `status`.

## Design choices

- Focus time means a free block of at least an hour between 09:00 and 18:00.
- The travel check compares location names. It doesn't look up real journey times.
- Like the scheduler, it doesn't yet read repeating events and will say so.
