"""Run every automation on its sample data."""
from automations.daily_brief import brief
from automations.expense_report import expenses
from automations.inbox_triage import triage
from automations.meeting_followup import followup
from automations.meeting_scheduler import scheduler

if __name__ == "__main__":
    for tool in (triage, scheduler, brief, followup, expenses):
        tool.main([])
