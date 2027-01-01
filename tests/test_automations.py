import tempfile
import unittest
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from automations.common.ics import Event, read_events, write_event
from automations.daily_brief.brief import find_issues, focus_blocks
from automations.expense_report.expenses import process
from automations.inbox_triage.triage import classify
from automations.meeting_followup.followup import parse_due, parse_notes
from automations.meeting_scheduler.scheduler import find_slots, render

NY, BERLIN, UTC = ZoneInfo("America/New_York"), ZoneInfo("Europe/Berlin"), ZoneInfo("UTC")


def at(hour, minute=0, tz=NY, day=12):
    return datetime(2027, 1, day, hour, minute, tzinfo=tz)


class Calendar(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "c.ics"

    def read(self, *fields):
        self.path.write_text("\n".join(["BEGIN:VEVENT", *fields, "END:VEVENT"]))
        return read_events(self.path, NY)

    def test_round_trip_keeps_time_and_special_characters(self):
        write_event(self.path, "A, B; C", at(9), at(10), "one\ntwo", "x", at(9))
        event, = read_events(self.path, NY)
        self.assertEqual((event.title, event.start, event.notes), ("A, B; C", at(9), "one\ntwo"))

    def test_reminder_inside_event_does_not_replace_its_details(self):
        event, = self.read("SUMMARY:Call", "DTSTART:20270112T140000Z", "DTEND:20270112T150000Z",
                           "DESCRIPTION:Real", "BEGIN:VALARM", "DESCRIPTION:Reminder", "END:VALARM")
        self.assertEqual(event.notes, "Real")

    def test_all_day_event(self):
        event, = self.read("SUMMARY:Holiday", "DTSTART;VALUE=DATE:20270112")
        self.assertTrue(event.all_day)

    def test_cancelled_event_is_ignored(self):
        self.assertEqual(self.read("STATUS:CANCELLED", "DTSTART:20270112T140000Z"), [])

    def test_repeating_event_is_refused(self):
        with self.assertRaisesRegex(ValueError, "repeats"):
            self.read("SUMMARY:Weekly", "DTSTART:20270112T140000Z", "DTEND:20270112T150000Z", "RRULE:FREQ=WEEKLY")


class Inbox(unittest.TestCase):
    rules = {"vip_senders": ["Boss@example.com"], "urgent_phrases": ["today"], "decision_phrases": ["approve"],
             "bulk_phrases": ["unsubscribe"], "delegate_to": {"Pat": ["invoice"]}}

    def bucket(self, body, sender="x@example.com"):
        return classify({"subject": "Hi", "body": body, "from_email": sender}, self.rules)[0]

    def test_buckets(self):
        self.assertEqual(self.bucket("Please approve"), "Needs a decision")
        self.assertEqual(self.bucket("Here is the invoice"), "Delegate")
        self.assertEqual(self.bucket("Sale today! Unsubscribe"), "Archive")
        self.assertEqual(self.bucket("Nice photos"), "Read later")

    def test_key_contact_is_never_archived_or_delegated(self):
        self.assertEqual(self.bucket("invoice, unsubscribe", "boss@example.com"), "Reply today")

    def test_matches_whole_words_only(self):
        self.assertEqual(self.bucket("The plan was disapproved"), "Read later")


class Scheduler(unittest.TestCase):
    def person(self, tz, busy=()):
        return {"name": "A B", "tz": tz, "start": time(9), "end": time(17), "busy": list(busy)}

    def test_slots_sit_inside_everyones_working_day(self):
        people = [self.person(NY), self.person(BERLIN)]
        slots = find_slots(people, date(2027, 1, 12), 1, 60)
        self.assertEqual(slots[0][1], at(9, 30))  # 15:30 in Berlin

    def test_buffer_around_meetings(self):
        person = self.person(NY, [(at(9), at(12)), (at(13, 15), at(17))])
        self.assertEqual(len(find_slots([person], date(2027, 1, 12), 1, 60)), 1)
        self.assertEqual(find_slots([person], date(2027, 1, 12), 1, 60, 15), [])

    def test_weekend_gives_no_slots_and_a_clear_message(self):
        slots = find_slots([self.person(NY)], date(2027, 1, 16), 2, 30)
        self.assertEqual(slots, [])
        self.assertIn("No shared time", render("X", 30, [self.person(NY)], slots))

    def test_daylight_saving_gap_between_countries(self):
        # From 14 March 2027 New York is 5 hours behind Berlin, not 6.
        people = [self.person(NY), self.person(BERLIN)]
        start = find_slots(people, date(2027, 3, 15), 1, 60)[0][1]
        self.assertEqual((start.astimezone(NY).hour, start.astimezone(BERLIN).hour), (10, 15))


class Brief(unittest.TestCase):
    def test_conflict_and_travel(self):
        a = Event("A", at(9), at(10), "Office 1")
        self.assertIn("Conflict", find_issues([a, Event("B", at(9, 30), at(11))])[0])
        self.assertIn("Travel", find_issues([a, Event("B", at(10, 10), at(11), "Office 2")])[0])
        self.assertEqual(find_issues([a, Event("B", at(10, 10), at(11), "Zoom")]), [])

    def test_focus_time_handles_overlaps_and_early_meetings(self):
        events = [Event("A", at(8), at(12)), Event("B", at(10), at(11)), Event("C", at(13), at(19))]
        self.assertEqual(focus_blocks(events, date(2027, 1, 12), NY), [(at(12), at(13))])


class FollowUp(unittest.TestCase):
    def test_weekday_means_the_next_one(self):
        tuesday = date(2027, 1, 12)
        self.assertEqual(parse_due("Friday", tuesday), date(2027, 1, 15))
        self.assertEqual(parse_due("tuesday", tuesday), date(2027, 1, 19))

    def test_missing_owner_and_date_are_left_empty(self):
        notes = parse_notes("Meeting: X\nDate: 2027-01-12\nAttendees: Ann\nACTION: book a room\n- ACTION: Ann to call Bo by tomorrow")
        self.assertEqual(notes["actions"], [
            {"owner": None, "task": "Book a room", "due": None},
            {"owner": "Ann", "task": "Call Bo", "due": date(2027, 1, 13)}])


class Expenses(unittest.TestCase):
    policy = {"currency": "USD", "rates": {"USD": "1", "EUR": "1.1"}, "receipt_required_from": "25",
              "limits": {"Meals": "50"}, "categories": {"Meals": ["cafe"]}}

    def row(self, **changes):
        return {"date": "2027-01-04", "merchant": "Cafe", "amount": "10", "currency": "EUR", "receipt": "yes", **changes}

    def test_converts_and_flags(self):
        rows = process([self.row(), self.row(), self.row(amount="50", receipt="no"), self.row(merchant="Other")], self.policy)
        self.assertEqual(rows[0]["amount_converted"], Decimal("11.00"))
        self.assertEqual([r["flags"] for r in rows],
                         ["", "possible duplicate", "receipt missing; over the 50 USD limit", "needs a category"])

    def test_unknown_currency_stops_the_report(self):
        with self.assertRaisesRegex(ValueError, "GBP"):
            process([self.row(currency="GBP")], self.policy)


if __name__ == "__main__":
    unittest.main()
