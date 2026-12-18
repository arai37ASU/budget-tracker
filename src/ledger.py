import numpy as np
import pandas as pd

DEBIT_NORMAL = {"Asset", "Expense"}


def load_ledger(path):
    ledger = pd.read_csv(path, parse_dates=["date"])
    ledger[["debit", "credit"]] = ledger[["debit", "credit"]].fillna(0.0)
    return ledger


def transaction_totals(ledger):
    totals = ledger.groupby("transaction_id", as_index=False).agg(
        date=("date", "first"),
        description=("description", "first"),
        lines=("account_id", "size"),
        total_debits=("debit", "sum"),
        total_credits=("credit", "sum"),
    )
    # compare at the cent level, otherwise float sums like 0.1 + 0.2 get flagged
    totals["difference"] = (totals["total_debits"] - totals["total_credits"]).round(2)
    totals["is_balanced"] = totals["difference"] == 0
    return totals


def find_unbalanced_transactions(ledger):
    totals = transaction_totals(ledger)
    return totals[~totals["is_balanced"]].reset_index(drop=True)


def overall_difference(ledger):
    return round(float(ledger["debit"].sum() - ledger["credit"].sum()), 2)


def ledger_is_balanced(ledger):
    # Has to be checked per transaction. Two errors in opposite directions
    # cancel out in the grand total.
    return find_unbalanced_transactions(ledger).empty


def find_unknown_accounts(ledger, accounts):
    return ledger[~ledger["account_id"].isin(accounts["account_id"])].reset_index(drop=True)


def balanced_entries_only(ledger):
    bad = find_unbalanced_transactions(ledger)["transaction_id"]
    return ledger[~ledger["transaction_id"].isin(bad)].reset_index(drop=True)


def trial_balance(ledger, accounts):
    sums = ledger.groupby("account_id", as_index=False)[["debit", "credit"]].sum().round(2)

    # outer join so postings to an account that isn't in the chart still show up
    tb = accounts.merge(sums, on="account_id", how="outer")
    tb["account_name"] = tb["account_name"].fillna("UNKNOWN ACCOUNT")
    tb["account_type"] = tb["account_type"].fillna("Unknown")
    tb[["debit", "credit"]] = tb[["debit", "credit"]].fillna(0.0)
    tb = tb.rename(columns={"debit": "total_debits", "credit": "total_credits"})

    net = (tb["total_debits"] - tb["total_credits"]).round(2)
    tb["normal_balance"] = np.where(tb["account_type"].isin(DEBIT_NORMAL), "Debit", "Credit")
    tb["debit_balance"] = np.where(net > 0, net, 0.0)
    tb["credit_balance"] = np.where(net < 0, -net, 0.0)

    tb = tb[["account_id", "account_name", "account_type", "normal_balance",
             "total_debits", "total_credits", "debit_balance", "credit_balance"]]
    return tb.sort_values("account_id").reset_index(drop=True)


def trial_balance_totals(tb):
    return round(float(tb["debit_balance"].sum()), 2), round(float(tb["credit_balance"].sum()), 2)
