"""Sort an inbox export into a short, ranked digest with draft replies.

Nothing is sent or deleted: the output is a document for a person to review.
"""
import argparse
import csv
import json
import re
from pathlib import Path

HERE = Path(__file__).parent
ORDER = ["Needs a decision", "Reply today", "Delegate", "Read later", "Archive"]


def mentions(text, phrases):
    """Return the phrases that appear in text as whole words."""
    return [p for p in phrases if re.search(rf"(?<!\w){re.escape(p)}(?!\w)", text, re.I)]


def classify(mail, rules):
    """Return (bucket, score, reasons, delegate)."""
    text = f"{mail['subject']}\n{mail['body']}"
    sender = mail["from_email"].lower()
    score, reasons = 0, []
    if sender in [v.lower() for v in rules["vip_senders"]]:
        score += 50
        reasons.append("key contact")
    for label, points, phrases in (("time-sensitive", 30, rules["urgent_phrases"]),
                                   ("asks for a decision", 25, rules["decision_phrases"])):
        found = mentions(text, phrases)
        if found:
            score += points
            reasons.append(f"{label} (\"{found[0]}\")")
    decision = mentions(text, rules["decision_phrases"])
    urgent = mentions(text, rules["urgent_phrases"])
    vip = "key contact" in reasons

    if not vip and mentions(text, rules["bulk_phrases"]):
        return "Archive", 0, ["newsletter or bulk mail"], None
    if decision:
        return "Needs a decision", score, reasons, None
    for person, phrases in rules["delegate_to"].items():
        found = mentions(text, phrases)
        if found and not vip:
            return "Delegate", score, reasons + [f"topic \"{found[0]}\""], person
    if vip or urgent:
        return "Reply today", score, reasons, None
    return "Read later", score, reasons or ["no action found"], None


def draft_reply(mail, bucket, delegate, rules):
    first = mail["from_name"].split()[0]
    exec_name, assistant = rules["executive"], rules["assistant"]
    middle = {
        "Needs a decision": f"I'm putting this in front of {exec_name} and will come back to you with a decision.",
        "Reply today": f"I'm flagging this for {exec_name} today and will follow up shortly.",
        "Delegate": f"{delegate} looks after this, so I'm passing it along and they will reply directly.",
    }.get(bucket)
    if not middle:
        return None
    return f"Hi {first},\n\nThanks for your note about \"{mail['subject']}\". {middle}\n\nBest,\n{assistant}\nOffice of {exec_name}"


def build_digest(mails, rules):
    buckets = {name: [] for name in ORDER}
    for mail in mails:
        bucket, score, reasons, delegate = classify(mail, rules)
        buckets[bucket].append((score, mail, reasons, delegate))
    lines = [f"# Inbox digest for {rules['executive']}", "",
             f"{len(mails)} emails: " + ", ".join(f"{len(buckets[b])} {b.lower()}" for b in ORDER) + ".", ""]
    drafts = []
    for name in ORDER:
        if not buckets[name]:
            continue
        lines += [f"## {name}", ""]
        for score, mail, reasons, delegate in sorted(buckets[name], key=lambda x: (-x[0], x[1]["received"])):
            owner = f" → {delegate}" if delegate else ""
            lines.append(f"- **{mail['subject']}** from {mail['from_name']}{owner}  \n  Why: {', '.join(reasons)}")
            reply = draft_reply(mail, name, delegate, rules)
            if reply:
                drafts += [f"### To {mail['from_name']}: {mail['subject']}", "", "```text", reply, "```", ""]
        lines.append("")
    if drafts:
        lines += ["## Draft replies to review", ""] + drafts
    return "\n".join(lines).rstrip() + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inbox", type=Path, default=HERE / "sample/inbox.csv")
    p.add_argument("--rules", type=Path, default=HERE / "sample/rules.json")
    p.add_argument("--out", type=Path, default=HERE / "output/digest.md")
    a = p.parse_args(argv)
    with open(a.inbox, newline="", encoding="utf-8-sig") as f:
        mails = list(csv.DictReader(f))
    rules = json.loads(a.rules.read_text(encoding="utf-8"))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(build_digest(mails, rules), encoding="utf-8")
    print(f"Sorted {len(mails)} emails: {a.out}")


if __name__ == "__main__":
    main()
