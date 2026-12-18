"""Run all the checks and write the reports and charts to output/.

Usage: python src/report.py
"""

import pandas as pd

from budget import actual_spending, budget_vs_actual, encumbrances_by_account, forecast_year_end, months_elapsed
from charts import write_charts
from config import AS_OF_DATE, DATA_DIR, FISCAL_YEAR, FISCAL_YEAR_START, OUTPUT_DIR
from ledger import (balanced_entries_only, find_unbalanced_transactions, find_unknown_accounts,
                    load_ledger, trial_balance, trial_balance_totals)


def load_data():
    accounts = pd.read_csv(DATA_DIR / "chart_of_accounts.csv")
    budget = pd.read_csv(DATA_DIR / "budget.csv")
    budget = budget[budget["fiscal_year"] == FISCAL_YEAR]
    ledger = load_ledger(DATA_DIR / "ledger.csv")
    pos = pd.read_csv(DATA_DIR / "open_purchase_orders.csv")
    return accounts, budget, ledger, pos


def add_total_row(tb):
    debits, credits = trial_balance_totals(tb)
    total = pd.DataFrame([{
        "account_id": "TOTAL",
        "total_debits": round(float(tb["total_debits"].sum()), 2),
        "total_credits": round(float(tb["total_credits"].sum()), 2),
        "debit_balance": debits,
        "credit_balance": credits,
    }])
    return pd.concat([tb, total], ignore_index=True)


def build_exceptions(unbalanced, unknown, bva, forecast):
    rows = []

    for _, t in unbalanced.iterrows():
        rows.append(["Unbalanced transaction", "High", t["transaction_id"],
                     f"{t['description']} on {t['date']:%Y-%m-%d}: debits {t['total_debits']:.2f}, "
                     f"credits {t['total_credits']:.2f}",
                     t["difference"]])

    for _, line in unknown.iterrows():
        rows.append(["Unknown account", "High", line["transaction_id"],
                     f"account {line['account_id']} is not in the chart of accounts",
                     line["debit"] - line["credit"]])

    for _, a in bva[bva["status"] == "Over budget"].iterrows():
        rows.append(["Over budget", "High", str(a["account_id"]),
                     f"{a['account_name']} is at {a['percent_used']}% including open POs",
                     -a["remaining"]])

    for _, a in forecast[forecast["projected_overspend"]].iterrows():
        rows.append(["Projected overspend", "Medium", str(a["account_id"]),
                     f"{a['account_name']} projected at {a['projected_year_end']:.2f} "
                     f"vs budget {a['annual_budget']:.2f}",
                     -a["projected_variance"]])

    for _, a in bva[bva["status"] == "Near limit"].iterrows():
        rows.append(["Near budget limit", "Low", str(a["account_id"]),
                     f"{a['account_name']} is at {a['percent_used']}%",
                     a["remaining"]])

    exceptions = pd.DataFrame(rows, columns=["exception_type", "severity", "reference", "description", "amount"])
    exceptions["amount"] = exceptions["amount"].astype(float).round(2)
    return exceptions


def main():
    accounts, budget, ledger, pos = load_data()
    ledger = ledger[ledger["date"] <= AS_OF_DATE]
    months = months_elapsed(FISCAL_YEAR_START, AS_OF_DATE)

    unbalanced = find_unbalanced_transactions(ledger)
    unknown = find_unknown_accounts(ledger, accounts)
    tb = trial_balance(ledger, accounts)

    # The trial balance uses every posted line so the imbalance shows up.
    # Budget numbers skip unbalanced transactions until someone fixes them.
    clean = balanced_entries_only(ledger)
    actual = actual_spending(clean, accounts)
    bva = budget_vs_actual(budget, accounts, actual, encumbrances_by_account(pos))
    forecast = forecast_year_end(budget, accounts, actual, months)
    exceptions = build_exceptions(unbalanced, unknown, bva, forecast)

    OUTPUT_DIR.mkdir(exist_ok=True)
    add_total_row(tb).to_csv(OUTPUT_DIR / "trial_balance.csv", index=False)
    bva.to_csv(OUTPUT_DIR / "budget_vs_actual.csv", index=False)
    forecast.to_csv(OUTPUT_DIR / "year_end_forecast.csv", index=False)
    exceptions.to_csv(OUTPUT_DIR / "exceptions.csv", index=False)
    write_charts(clean, accounts, budget, bva, forecast, FISCAL_YEAR_START, months, OUTPUT_DIR / "charts")

    debits, credits = trial_balance_totals(tb)
    print(f"FY{FISCAL_YEAR} as of {AS_OF_DATE:%Y-%m-%d} ({months} months)")
    print(f"Trial balance: debits {debits:,.2f}  credits {credits:,.2f}  diff {debits - credits:,.2f}")
    print(f"Unbalanced transactions: {len(unbalanced)}")
    print(f"Over budget: {(bva['status'] == 'Over budget').sum()}")
    print(f"Projected to overspend: {forecast['projected_overspend'].sum()}")
    print(f"Wrote 4 reports and charts to {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
