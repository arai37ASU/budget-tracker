import pandas as pd

from ledger import (balanced_entries_only, find_unbalanced_transactions, find_unknown_accounts,
                    ledger_is_balanced, overall_difference, trial_balance, trial_balance_totals)

ACCOUNTS = pd.DataFrame({
    "account_id": [1000, 2000, 5500],
    "account_name": ["Cash", "Accounts Payable", "Travel"],
    "account_type": ["Asset", "Liability", "Expense"],
})


def make_ledger(lines):
    df = pd.DataFrame(lines, columns=["transaction_id", "account_id", "debit", "credit"])
    df["date"] = pd.Timestamp("2025-08-01")
    df["description"] = "test"
    return df


def test_balanced_entries():
    ledger = make_ledger([
        ("T1", 5500, 500.00, 0),
        ("T1", 1000, 0, 500.00),
        ("T2", 5500, 300.00, 0),
        ("T2", 1000, 0, 100.00),
        ("T2", 2000, 0, 200.00),
    ])
    assert ledger_is_balanced(ledger)
    assert overall_difference(ledger) == 0


def test_float_rounding_not_flagged():
    ledger = make_ledger([
        ("T1", 5500, 0.10, 0),
        ("T1", 5500, 0.20, 0),
        ("T1", 1000, 0, 0.30),
    ])
    assert ledger_is_balanced(ledger)


def test_unbalanced_entry_flagged():
    ledger = make_ledger([
        ("T1", 5500, 500.00, 0),
        ("T1", 1000, 0, 500.00),
        ("T2", 5500, 415.20, 0),
        ("T2", 1000, 0, 451.20),
    ])
    bad = find_unbalanced_transactions(ledger)
    assert list(bad["transaction_id"]) == ["T2"]
    assert bad.loc[0, "difference"] == -36.00
    assert not ledger_is_balanced(ledger)


def test_offsetting_errors():
    # each transaction is off by 50 in opposite directions, so the total looks fine
    ledger = make_ledger([
        ("T1", 5500, 100.00, 0),
        ("T1", 1000, 0, 50.00),
        ("T2", 5500, 50.00, 0),
        ("T2", 1000, 0, 100.00),
    ])
    assert overall_difference(ledger) == 0
    assert set(find_unbalanced_transactions(ledger)["transaction_id"]) == {"T1", "T2"}


def test_balanced_entries_only():
    ledger = make_ledger([
        ("T1", 5500, 500.00, 0),
        ("T1", 1000, 0, 500.00),
        ("T2", 5500, 1284.00, 0),
    ])
    assert set(balanced_entries_only(ledger)["transaction_id"]) == {"T1"}


def test_trial_balance():
    ledger = make_ledger([
        ("T1", 1000, 1000.00, 0),
        ("T1", 2000, 0, 1000.00),
        ("T2", 5500, 400.00, 0),
        ("T2", 1000, 0, 400.00),
    ])
    tb = trial_balance(ledger, ACCOUNTS).set_index("account_id")
    assert tb.loc[1000, "debit_balance"] == 600.00
    assert tb.loc[2000, "credit_balance"] == 1000.00
    assert tb.loc[5500, "debit_balance"] == 400.00
    assert trial_balance_totals(tb) == (1000.00, 1000.00)


def test_unknown_account():
    ledger = make_ledger([
        ("T1", 5999, 75.00, 0),
        ("T1", 1000, 0, 75.00),
    ])
    assert list(find_unknown_accounts(ledger, ACCOUNTS)["account_id"]) == [5999]
    tb = trial_balance(ledger, ACCOUNTS).set_index("account_id")
    assert tb.loc[5999, "account_name"] == "UNKNOWN ACCOUNT"
    assert trial_balance_totals(tb) == (75.00, 75.00)
