import pandas as pd

from budget import budget_vs_actual, forecast_year_end
from ledger import find_unbalanced_transactions, find_unknown_accounts
from report import build_exceptions

ACCOUNTS = pd.DataFrame({
    "account_id": [1000, 5400, 5500],
    "account_name": ["Cash", "Computer Hardware", "Travel"],
    "account_type": ["Asset", "Expense", "Expense"],
})
BUDGET = pd.DataFrame({"account_id": [5400, 5500], "annual_budget": [10_000.00, 6_000.00]})


def test_exceptions_list_every_kind_of_problem_once():
    ledger = pd.DataFrame({
        "transaction_id": ["T1", "T1", "T2"],
        "date": pd.Timestamp("2025-09-01"),
        "account_id": [5500, 1000, 5500],
        "debit": [100.00, 0, 250.00],
        "credit": [0, 100.00, 0],
        "description": "test",
    })
    actual = pd.Series({5400: 3_000.00, 5500: 3_600.00})          # travel: 600/month
    encumbered = pd.Series({5400: 8_000.00})                      # hardware: 11,000 committed
    comparison = budget_vs_actual(BUDGET, ACCOUNTS, actual, encumbered)
    forecast = forecast_year_end(BUDGET, ACCOUNTS, actual, months=6)

    exceptions = build_exceptions(find_unbalanced_transactions(ledger),
                                  find_unknown_accounts(ledger, ACCOUNTS), comparison, forecast)

    found = list(zip(exceptions["exception_type"], exceptions["reference"], exceptions["amount"]))
    assert found == [
        ("Unbalanced transaction", "T2", 250.00),
        ("Over budget", "5400", 1_000.00),
        ("Projected overspend", "5500", 1_200.00),
    ]
