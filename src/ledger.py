"""Double-entry validation and the trial balance.

In double-entry bookkeeping every transaction is recorded as at least one
debit and at least one credit, and the debits must equal the credits.
If that holds for every transaction, it also holds for the ledger as a
whole, and the trial balance (every account's balance, listed side by side)
comes out even.
"""

import numpy as np
import pandas as pd

# Assets and expenses normally carry a debit balance. Liabilities, equity
# and revenue normally carry a credit balance.
DEBIT_NORMAL_TYPES = {"Asset", "Expense"}


def load_ledger(path):
    ledger = pd.read_csv(path, parse_dates=["date"])
    ledger[["debit", "credit"]] = ledger[["debit", "credit"]].fillna(0.0)
    return ledger


def transaction_totals(ledger):
    """One row per transaction with its total debits, total credits and the gap."""
    totals = ledger.groupby("transaction_id", as_index=False).agg(
        date=("date", "first"),
        description=("description", "first"),
        line_count=("account_id", "size"),
        total_debits=("debit", "sum"),
        total_credits=("credit", "sum"),
    )
    # Round to cents before comparing so float noise (0.1 + 0.2) is not an error.
    totals["difference"] = (totals["total_debits"] - totals["total_credits"]).round(2)
    totals["is_balanced"] = totals["difference"] == 0
    return totals


def find_unbalanced_transactions(ledger):
    totals = transaction_totals(ledger)
    return totals[~totals["is_balanced"]].reset_index(drop=True)


def overall_difference(ledger):
    """Total debits minus total credits across the whole ledger."""
    return round(float(ledger["debit"].sum() - ledger["credit"].sum()), 2)


def ledger_is_balanced(ledger):
    """True only if every transaction balances.

    Checking the overall totals alone is not enough: two mistakes that are
    off by the same amount in opposite directions cancel out in the grand
    total but are still two wrong transactions.
    """
    return find_unbalanced_transactions(ledger).empty


def find_unknown_accounts(ledger, accounts):
    """Ledger lines posted to an account that is not in the chart of accounts."""
    known = set(accounts["account_id"])
    return ledger[~ledger["account_id"].isin(known)].reset_index(drop=True)


def balanced_entries_only(ledger):
    """The ledger with every line of an unbalanced transaction removed."""
    bad_ids = set(find_unbalanced_transactions(ledger)["transaction_id"])
    return ledger[~ledger["transaction_id"].isin(bad_ids)].reset_index(drop=True)


def trial_balance(ledger, accounts):
    """Each account's net balance, shown in the debit or the credit column.

    If the ledger balances, the two columns have the same total.
    """
    sums = ledger.groupby("account_id", as_index=False)[["debit", "credit"]].sum().round(2)
    # Outer join so an account missing from the chart still shows up
    # instead of silently dropping out of the totals.
    tb = accounts.merge(sums, on="account_id", how="outer")
    tb["account_name"] = tb["account_name"].fillna("UNKNOWN ACCOUNT")
    tb["account_type"] = tb["account_type"].fillna("Unknown")
    tb[["debit", "credit"]] = tb[["debit", "credit"]].fillna(0.0)

    net = (tb["debit"] - tb["credit"]).round(2)
    tb["normal_balance"] = np.where(tb["account_type"].isin(DEBIT_NORMAL_TYPES), "Debit", "Credit")
    tb["debit_balance"] = np.where(net > 0, net, 0.0)
    tb["credit_balance"] = np.where(net < 0, -net, 0.0)

    tb = tb.rename(columns={"debit": "total_debits", "credit": "total_credits"})
    columns = ["account_id", "account_name", "account_type", "normal_balance",
               "total_debits", "total_credits", "debit_balance", "credit_balance"]
    return tb[columns].sort_values("account_id").reset_index(drop=True)


def trial_balance_totals(tb):
    """(total of debit balances, total of credit balances)."""
    return round(float(tb["debit_balance"].sum()), 2), round(float(tb["credit_balance"].sum()), 2)
