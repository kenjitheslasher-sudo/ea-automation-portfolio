# Expense report

**Problem:** Trip expenses come in several currencies, and reports are sent back for missing receipts or items over the limit.

**What it does:** Converts everything to one currency, sorts it into categories and lists what to fix before submitting: missing receipts, possible duplicates, items over the limit and items with no category.

**Example:** From [7 expenses](sample/expenses.csv), the [summary](output/summary.md) finds 4 to check.

## Use it

```sh
python -m automations.expense_report.expenses --expenses private/expenses.csv --policy private/policy.json --out private/expenses
```

The expense file needs the columns `date`, `merchant`, `amount`, `currency` and `receipt`. Exchange rates, limits and categories are in [policy.json](sample/policy.json). The sample rates are made up, so replace them with your company's.

## Design choices

- Flagged items stay in the totals, because a person should decide whether to remove them.
- An unknown currency stops the report, so the total is never quietly wrong.
- Limits apply to each line, so a hotel bill for several nights needs one line per night.
