# Meeting follow-up

**Problem:** Actions agreed in a meeting stay in someone's notes, with no owner or date, and are forgotten.

**What it does:** Finds the decisions and actions in the notes, works out dates such as "by Friday", and produces a follow-up email and a task list.

**Example:** [These notes](sample/notes.md) become [this email](output/email.txt) and [this task list](output/actions.csv).

## Use it

```sh
python -m automations.meeting_followup.followup --notes private/notes.md --sender "Your name" --out private/followup
```

Start the notes with `Meeting:`, `Date:` and `Attendees:` lines. Then mark items as you type:

```text
DECISION: Launch in March
ACTION: Priya to send the budget by Friday
```

## Design choices

- Marking actions while taking notes is a small habit that makes the result dependable.
- If an action has no owner or date, the email says "to confirm" instead of guessing.
