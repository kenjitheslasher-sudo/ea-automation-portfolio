"""Turn a list of expenses into a checked report in one currency."""
import argparse
import csv
import json
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

HERE = Path(__file__).parent


def categorise(merchant, categories):
    for name, words in categories.items():
        if any(w.lower() in merchant.lower() for w in words):
            return name
    return "Uncategorised"


def process(rows, policy):
    seen, out = set(), []
    for row in rows:
        currency = row["currency"].strip().upper()
        if currency not in policy["rates"]:
            raise ValueError(f"No exchange rate for {currency}. Add it to the policy file.")
        original = Decimal(row["amount"])
        amount = (original * Decimal(policy["rates"][currency])).quantize(Decimal("0.01"), ROUND_HALF_UP)
        category = categorise(row["merchant"], policy["categories"])
        flags = []
        key = (row["date"], row["merchant"].strip().lower(), original, currency)
        if key in seen:
            flags.append("possible duplicate")
        seen.add(key)
        if row["receipt"].strip().lower() != "yes" and amount >= Decimal(policy["receipt_required_from"]):
            flags.append("receipt missing")
        limit = policy["limits"].get(category)
        if limit and amount > Decimal(limit):
            flags.append(f"over the {limit} {policy['currency']} limit")
        if category == "Uncategorised":
            flags.append("needs a category")
        out.append({**row, "category": category, "amount_converted": amount, "flags": "; ".join(flags)})
    return out


def render(rows, policy):
    cur, totals = policy["currency"], defaultdict(Decimal)
    for r in rows:
        totals[r["category"]] += r["amount_converted"]
    flagged = [r for r in rows if r["flags"]]
    lines = ["# Expense report", "", f"{len(rows)} expenses, {sum(totals.values(), Decimal(0)):,.2f} {cur} in total. {len(flagged)} to check before submitting.", "",
             f"| Category | Total ({cur}) |", "|---|---:|"]
    lines += [f"| {c} | {t:,.2f} |" for c, t in sorted(totals.items(), key=lambda x: -x[1])]
    if flagged:
        lines += ["", "## Check before submitting", ""]
        lines += [f"- {r['date']} {r['merchant']}, {r['amount_converted']:,.2f} {cur}: {r['flags']}" for r in flagged]
    return "\n".join(lines + ["", "Totals include the flagged items.", ""])


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--expenses", type=Path, default=HERE / "sample/expenses.csv")
    p.add_argument("--policy", type=Path, default=HERE / "sample/policy.json")
    p.add_argument("--out", type=Path, default=HERE / "output")
    a = p.parse_args(argv)
    with open(a.expenses, newline="", encoding="utf-8-sig") as f:
        raw = list(csv.DictReader(f))
    policy = json.loads(a.policy.read_text(encoding="utf-8"))
    rows = process(raw, policy)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "summary.md").write_text(render(rows, policy), encoding="utf-8")
    with open(a.out / "report.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["date", "merchant", "amount", "currency", "receipt", "category", "amount_converted", "flags"], extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"Checked {len(rows)} expenses: {a.out / 'summary.md'}")


if __name__ == "__main__":
    main()
