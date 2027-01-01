# Inbox triage

**Problem:** A busy inbox mixes decisions, routine requests and newsletters. Reading it in order means the important things wait.

**What it does:** Sorts each email into one of five groups (needs a decision, reply today, delegate, read later, archive), says why, and drafts a reply where one is needed.

**Example:** From [8 emails](sample/inbox.csv), the [digest](output/digest.md) puts two decisions at the top and sends the invoice to Finance.

## Use it

```sh
python -m automations.inbox_triage.triage --inbox private/inbox.csv --rules private/rules.json --out private/digest.md
```

The inbox file needs the columns `received`, `from_name`, `from_email`, `subject` and `body`. Key contacts, phrases and who handles what are set in [rules.json](sample/rules.json), so no code changes are needed.

## Design choices

- Key contacts are never archived or delegated automatically.
- It uses plain rules rather than AI, so the same email always gets the same result. The trade-off is that it misses requests worded in ways the rules don't list.
