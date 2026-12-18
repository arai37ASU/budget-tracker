import pandas as pd

from ledger import (
    balanced_entries_only,
    find_unbalanced_transactions,
    find_unknown_accounts,
    ledger_is_balanced,
    overall_difference,
    trial_balance,
    trial_balance_totals,
)

ACCOUNTS = pd.DataFrame({
    "account_id": [1000, 2000, 5500],
    "account_name": ["Cash", "Accounts Payable", "Travel"],
    "account_type": ["Asset", "Liability", "Expense"],
})


def make_ledger(lines):
    """lines: (transaction_id, account_id, debit, credit)"""
    ledger = pd.DataFrame(lines, columns=["transaction_id", "account_id", "debit", "credit"])
    ledger["date"] = pd.Timestamp("2025-08-01")
    ledger["description"] = "test"
    return ledger


def test_balanced_transactions_pass():
    ledger = make_ledger([
        ("T1", 5500, 500.00, 0),
        ("T1", 1000, 0, 500.00),
        # A split entry: one debit paid from two places.
        ("T2", 5500, 300.00, 0),
        ("T2", 1000, 0, 100.00),
        ("T2", 2000, 0, 200.00),
    ])
    assert ledger_is_balanced(ledger)
    assert find_unbalanced_transactions(ledger).empty
    assert overall_difference(ledger) == 0


def test_cent_rounding_is_not_flagged():
    # 0.1 + 0.2 is 0.30000000000000004 in floating point.
    ledger = make_ledger([
        ("T1", 5500, 0.10, 0),
        ("T1", 5500, 0.20, 0),
        ("T1", 1000, 0, 0.30),
    ])
    assert ledger_is_balanced(ledger)


def test_unbalanced_transaction_is_flagged_with_its_difference():
    ledger = make_ledger([
        ("T1", 5500, 500.00, 0),
        ("T1", 1000, 0, 500.00),
        ("T2", 5500, 415.20, 0),   # digits transposed on the credit side
        ("T2", 1000, 0, 451.20),
    ])
    unbalanced = find_unbalanced_transactions(ledger)
    assert list(unbalanced["transaction_id"]) == ["T2"]
    assert unbalanced.loc[0, "difference"] == -36.00
    assert not ledger_is_balanced(ledger)


def test_offsetting_errors_balance_overall_but_are_still_caught():
    ledger = make_ledger([
        ("T1", 5500, 100.00, 0),   # debits 50 too high
        ("T1", 1000, 0, 50.00),
        ("T2", 5500, 50.00, 0),    # credits 50 too high
        ("T2", 1000, 0, 100.00),
    ])
    assert overall_difference(ledger) == 0
    assert set(find_unbalanced_transactions(ledger)["transaction_id"]) == {"T1", "T2"}


def test_balanced_entries_only_drops_every_line_of_a_bad_transaction():
    ledger = make_ledger([
        ("T1", 5500, 500.00, 0),
        ("T1", 1000, 0, 500.00),
        ("T2", 5500, 1284.00, 0),  # credit line never entered
    ])
    clean = balanced_entries_only(ledger)
    assert set(clean["transaction_id"]) == {"T1"}


def test_trial_balance_columns_total_equal_for_a_balanced_ledger():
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


def test_unknown_account_is_reported_and_kept_in_trial_balance():
    ledger = make_ledger([
        ("T1", 5999, 75.00, 0),
        ("T1", 1000, 0, 75.00),
    ])
    assert list(find_unknown_accounts(ledger, ACCOUNTS)["account_id"]) == [5999]
    tb = trial_balance(ledger, ACCOUNTS).set_index("account_id")
    assert tb.loc[5999, "account_name"] == "UNKNOWN ACCOUNT"
    assert trial_balance_totals(tb) == (75.00, 75.00)
