import pandas as pd
import pytest

from budget import actual_spending, budget_vs_actual, encumbrances_by_account, forecast_year_end, months_elapsed

ACCOUNTS = pd.DataFrame({
    "account_id": [1000, 5400, 5500, 5600],
    "account_name": ["Cash", "Computer Hardware", "Travel", "Training"],
    "account_type": ["Asset", "Expense", "Expense", "Expense"],
})

BUDGET = pd.DataFrame({
    "account_id": [5400, 5500, 5600],
    "annual_budget": [10000.00, 6000.00, 1000.00],
})


def test_actual_spending_with_refund():
    ledger = pd.DataFrame({
        "account_id": [5500, 5500, 1000],
        "debit": [1000.00, 0, 0],
        "credit": [0, 200.00, 800.00],
    })
    assert actual_spending(ledger, ACCOUNTS).to_dict() == {5500: 800.00}


def test_encumbrances():
    actual = pd.Series({5400: 4000.00, 5500: 3000.00})
    pos = pd.DataFrame({"account_id": [5400, 5400], "open_amount": [5000.00, 2500.00]})
    bva = budget_vs_actual(BUDGET, ACCOUNTS, actual, encumbrances_by_account(pos)).set_index("account_id")

    hw = bva.loc[5400]
    assert hw["encumbered"] == 7500.00
    assert hw["committed"] == 11500.00
    assert hw["remaining"] == -1500.00
    assert hw["percent_used"] == 115.0
    assert hw["status"] == "Over budget"

    travel = bva.loc[5500]
    assert travel["encumbered"] == 0
    assert travel["remaining"] == 3000.00
    assert travel["percent_used"] == 50.0
    assert travel["status"] == "Within budget"

    # no spending and no POs
    assert bva.loc[5600, "remaining"] == 1000.00


def test_near_limit():
    actual = pd.Series({5500: 5500.00})
    bva = budget_vs_actual(BUDGET, ACCOUNTS, actual, pd.Series(dtype=float)).set_index("account_id")
    assert bva.loc[5500, "percent_used"] == pytest.approx(91.7)
    assert bva.loc[5500, "status"] == "Near limit"


def test_months_elapsed():
    start = pd.Timestamp("2025-07-01")
    assert months_elapsed(start, pd.Timestamp("2025-07-31")) == 1
    assert months_elapsed(start, pd.Timestamp("2025-12-31")) == 6
    assert months_elapsed(start, pd.Timestamp("2026-06-30")) == 12
    with pytest.raises(ValueError):
        months_elapsed(start, pd.Timestamp("2026-07-31"))


def test_forecast():
    actual = pd.Series({5400: 4800.00, 5500: 3600.00})
    fc = forecast_year_end(BUDGET, ACCOUNTS, actual, months=6).set_index("account_id")

    assert fc.loc[5500, "average_monthly"] == 600.00
    assert fc.loc[5500, "projected_year_end"] == 7200.00
    assert fc.loc[5500, "projected_variance"] == -1200.00
    assert fc.loc[5500, "projected_overspend"]

    assert fc.loc[5400, "projected_year_end"] == 9600.00
    assert not fc.loc[5400, "projected_overspend"]

    assert fc.loc[5600, "projected_year_end"] == 0
    assert not fc.loc[5600, "projected_overspend"]


def test_forecast_exactly_on_budget():
    fc = forecast_year_end(BUDGET, ACCOUNTS, pd.Series({5500: 3000.00}), months=6).set_index("account_id")
    assert fc.loc[5500, "projected_year_end"] == 6000.00
    assert not fc.loc[5500, "projected_overspend"]
