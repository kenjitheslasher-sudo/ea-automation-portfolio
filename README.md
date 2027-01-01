# Executive assistant automations

Five small tools for the work that fills an executive assistant's day: email, scheduling, briefings, meeting follow-up and expenses. Each one does the sorting and checking, then hands over a draft for a person to approve.

Built by Kevin Klyde Mata. **[Visit my website](https://kenjitheslasher-sudo.github.io/ea-automation-portfolio/)** to see my services, background and contact details.

| The problem | The automation | See the result |
|---|---|---|
| Important emails get buried | [Inbox triage](automations/inbox_triage) ranks emails and drafts replies | [Digest](automations/inbox_triage/output/digest.md) |
| Finding a time across time zones takes a long email chain | [Meeting scheduler](automations/meeting_scheduler) finds times that suit everyone | [Options](automations/meeting_scheduler/output/options.md) |
| The day starts with checking several apps | [Daily brief](automations/daily_brief) puts the day on one page and spots clashes | [Brief](automations/daily_brief/output/brief.md) |
| Actions agreed in meetings get lost | [Meeting follow-up](automations/meeting_followup) lists the actions and drafts the email | [Email](automations/meeting_followup/output/email.txt) |
| Expense reports come back with errors | [Expense report](automations/expense_report) converts, sorts and checks each item | [Summary](automations/expense_report/output/summary.md) |

All names, emails and figures here are fictional.

## How I approach automation

- **A person approves everything.** No tool sends, deletes or books anything.
- **Show the reason.** Every ranked email and flagged expense says why.
- **Don't guess.** A missing owner, date or exchange rate is pointed out, not filled in.
- **Keep private data private.** Everything runs on your own computer, with no accounts or outside services.

## Try it

You need Python 3.10 or later. On Windows, run `pip install -r requirements.txt` first to get time zone data.

```sh
python run_all.py            # run all five on the sample data
python -m unittest           # run the tests
```

Each folder explains how to use your own files. Keep those in a folder called `private/`, which Git ignores.

## What's next

The tools read files exported from email, calendar and spreadsheet apps. The next step is to connect them directly to those apps and run the daily brief on a schedule.
