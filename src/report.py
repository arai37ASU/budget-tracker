"""Read the data files, run every check, and write the CSV reports to output/.

Reports:
- trial_balance.csv      every account's balance, with a TOTAL row
- budget_vs_actual.csv   budget, actual, encumbered, remaining, percent used
- year_end_forecast.csv  projected full-year spending per account
- exceptions.csv         everything that needs a person to look at it

Run from the project root:  python src/report.py
"""

import pandas as pd

from budget import actual_spending, budget_vs_actual, encumbrances_by_account, forecast_year_end, months_elapsed
from config import AS_OF_DATE, DATA_DIR, FISCAL_YEAR, FISCAL_YEAR_START, OUTPUT_DIR
from ledger import (
    balanced_entries_only,
    find_unbalanced_transactions,
    find_unknown_accounts,
    load_ledger,
    trial_balance,
    trial_balance_totals,
)

EXCEPTION_COLUMNS = ["exception_type", "severity", "reference", "description", "amount"]


def load_data():
    accounts = pd.read_csv(DATA_DIR / "chart_of_accounts.csv")
    budget = pd.read_csv(DATA_DIR / "budget.csv")
    budget = budget[budget["fiscal_year"] == FISCAL_YEAR]
    ledger = load_ledger(DATA_DIR / "ledger.csv")
    purchase_orders = pd.read_csv(DATA_DIR / "open_purchase_orders.csv")
    return accounts, budget, ledger, purchase_orders


def with_total_row(tb):
    debits, credits = trial_balance_totals(tb)
    total = {"account_id": "TOTAL", "debit_balance": debits, "credit_balance": credits,
             "total_debits": round(float(tb["total_debits"].sum()), 2),
             "total_credits": round(float(tb["total_credits"].sum()), 2)}
    return pd.concat([tb, pd.DataFrame([total])], ignore_index=True)


def build_exceptions(unbalanced, unknown, comparison, forecast):
    """Collect every problem into one table, most serious first."""
    rows = []
    for _, txn in unbalanced.iterrows():
        rows.append(("Unbalanced transaction", "High", txn["transaction_id"],
                     f"{txn['date']:%Y-%m-%d} {txn['description']}: debits {txn['total_debits']:,.2f}, "
                     f"credits {txn['total_credits']:,.2f}. Excluded from budget figures.",
                     txn["difference"]))
    for _, line in unknown.iterrows():
        rows.append(("Unknown account", "High", line["transaction_id"],
                     f"Line posted to account {line['account_id']}, which is not in the chart of accounts.",
                     line["debit"] - line["credit"]))
    for _, acct in comparison[comparison["status"] == "Over budget"].iterrows():
        rows.append(("Over budget", "High", str(acct["account_id"]),
                     f"{acct['account_name']}: spent plus open orders is {acct['percent_used']}% of budget.",
                     -acct["remaining"]))
    for _, acct in forecast[forecast["projected_overspend"]].iterrows():
        rows.append(("Projected overspend", "Medium", str(acct["account_id"]),
                     f"{acct['account_name']}: at {acct['average_monthly']:,.2f} a month, "
                     f"year-end spending reaches {acct['projected_year_end']:,.2f} "
                     f"against a budget of {acct['annual_budget']:,.2f}.",
                     -acct["projected_variance"]))
    for _, acct in comparison[comparison["status"] == "Near limit"].iterrows():
        rows.append(("Near budget limit", "Low", str(acct["account_id"]),
                     f"{acct['account_name']}: {acct['percent_used']}% of budget committed.",
                     acct["remaining"]))
    exceptions = pd.DataFrame(rows, columns=EXCEPTION_COLUMNS)
    exceptions["amount"] = exceptions["amount"].astype(float).round(2)
    return exceptions


def main():
    accounts, budget, ledger, purchase_orders = load_data()
    ledger = ledger[ledger["date"] <= AS_OF_DATE]
    months = months_elapsed(FISCAL_YEAR_START, AS_OF_DATE)

    # Validation runs on every posted line, so the trial balance shows the
    # imbalance. Budget figures use only balanced transactions, so a bad
    # entry cannot inflate or hide spending until it is corrected.
    unbalanced = find_unbalanced_transactions(ledger)
    unknown = find_unknown_accounts(ledger, accounts)
    tb = trial_balance(ledger, accounts)

    actual = actual_spending(balanced_entries_only(ledger), accounts)
    comparison = budget_vs_actual(budget, accounts, actual, encumbrances_by_account(purchase_orders))
    forecast = forecast_year_end(budget, accounts, actual, months)
    exceptions = build_exceptions(unbalanced, unknown, comparison, forecast)

    OUTPUT_DIR.mkdir(exist_ok=True)
    with_total_row(tb).to_csv(OUTPUT_DIR / "trial_balance.csv", index=False)
    comparison.to_csv(OUTPUT_DIR / "budget_vs_actual.csv", index=False)
    forecast.to_csv(OUTPUT_DIR / "year_end_forecast.csv", index=False)
    exceptions.to_csv(OUTPUT_DIR / "exceptions.csv", index=False)

    debits, credits = trial_balance_totals(tb)
    print(f"FY{FISCAL_YEAR} reports as of {AS_OF_DATE:%Y-%m-%d} ({months} of 12 months)")
    print(f"Trial balance: debits {debits:,.2f}, credits {credits:,.2f}, "
          f"difference {debits - credits:,.2f}")
    print(f"Unbalanced transactions: {len(unbalanced)}")
    print(f"Accounts over budget (incl. open POs): {(comparison['status'] == 'Over budget').sum()}")
    print(f"Accounts projected to overspend: {forecast['projected_overspend'].sum()}")
    print(f"Exceptions written: {len(exceptions)}")
    print(f"Reports saved to {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
