import pandas as pd
import pytest

from budget import (
    actual_spending,
    budget_vs_actual,
    encumbrances_by_account,
    forecast_year_end,
    months_elapsed,
)

ACCOUNTS = pd.DataFrame({
    "account_id": [1000, 5400, 5500, 5600],
    "account_name": ["Cash", "Computer Hardware", "Travel", "Training"],
    "account_type": ["Asset", "Expense", "Expense", "Expense"],
})

BUDGET = pd.DataFrame({
    "account_id": [5400, 5500, 5600],
    "annual_budget": [10_000.00, 6_000.00, 1_000.00],
})


def make_ledger(lines):
    """lines: (account_id, debit, credit)"""
    return pd.DataFrame(lines, columns=["account_id", "debit", "credit"])


def test_actual_spending_nets_refunds_and_ignores_non_expense_accounts():
    ledger = make_ledger([
        (5500, 1_000.00, 0),
        (5500, 0, 200.00),       # refund
        (1000, 0, 800.00),       # cash side, not an expense
    ])
    actual = actual_spending(ledger, ACCOUNTS)
    assert actual.to_dict() == {5500: 800.00}


def test_encumbrance_math():
    actual = pd.Series({5400: 4_000.00, 5500: 3_000.00}, name="actual")
    purchase_orders = pd.DataFrame({
        "account_id": [5400, 5400],
        "open_amount": [5_000.00, 2_500.00],
    })
    encumbered = encumbrances_by_account(purchase_orders)
    report = budget_vs_actual(BUDGET, ACCOUNTS, actual, encumbered).set_index("account_id")

    hardware = report.loc[5400]
    assert hardware["encumbered"] == 7_500.00
    assert hardware["committed"] == 11_500.00      # 4,000 spent + 7,500 on order
    assert hardware["remaining"] == -1_500.00
    assert hardware["percent_used"] == 115.0
    assert hardware["status"] == "Over budget"

    travel = report.loc[5500]                       # no purchase orders
    assert travel["encumbered"] == 0
    assert travel["remaining"] == 3_000.00
    assert travel["percent_used"] == 50.0
    assert travel["status"] == "Within budget"

    training = report.loc[5600]                     # no spending at all
    assert training["committed"] == 0
    assert training["remaining"] == 1_000.00


def test_near_limit_status():
    actual = pd.Series({5500: 5_500.00})
    report = budget_vs_actual(BUDGET, ACCOUNTS, actual, pd.Series(dtype=float)).set_index("account_id")
    assert report.loc[5500, "percent_used"] == pytest.approx(91.7)
    assert report.loc[5500, "status"] == "Near limit"


def test_months_elapsed_counts_the_as_of_month():
    start = pd.Timestamp("2025-07-01")
    assert months_elapsed(start, pd.Timestamp("2025-07-31")) == 1
    assert months_elapsed(start, pd.Timestamp("2025-12-31")) == 6
    assert months_elapsed(start, pd.Timestamp("2026-06-30")) == 12
    with pytest.raises(ValueError):
        months_elapsed(start, pd.Timestamp("2026-07-31"))


def test_forecast_uses_average_monthly_spend_and_flags_overspend():
    # Six months in: travel spent 3,600 (600/month), hardware 4,800 (800/month).
    actual = pd.Series({5400: 4_800.00, 5500: 3_600.00})
    forecast = forecast_year_end(BUDGET, ACCOUNTS, actual, months=6).set_index("account_id")

    travel = forecast.loc[5500]
    assert travel["average_monthly"] == 600.00
    assert travel["projected_year_end"] == 7_200.00
    assert travel["projected_variance"] == -1_200.00
    assert travel["projected_overspend"]

    hardware = forecast.loc[5400]
    assert hardware["projected_year_end"] == 9_600.00
    assert not hardware["projected_overspend"]

    training = forecast.loc[5600]
    assert training["projected_year_end"] == 0
    assert not training["projected_overspend"]


def test_spending_exactly_on_budget_is_not_flagged():
    actual = pd.Series({5500: 3_000.00})            # 500/month -> exactly 6,000
    forecast = forecast_year_end(BUDGET, ACCOUNTS, actual, months=6).set_index("account_id")
    assert forecast.loc[5500, "projected_year_end"] == 6_000.00
    assert not forecast.loc[5500, "projected_overspend"]
