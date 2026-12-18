import pandas as pd

from budget import budget_vs_actual, forecast_year_end
from charts import write_charts

ACCOUNTS = pd.DataFrame({
    "account_id": [1000, 5500],
    "account_name": ["Cash", "Travel"],
    "account_type": ["Asset", "Expense"],
})
BUDGET = pd.DataFrame({"account_id": [5500], "annual_budget": [6000.00]})


def test_write_charts(tmp_path):
    ledger = pd.DataFrame({
        "transaction_id": ["T1", "T1"],
        "date": pd.Timestamp("2025-08-15"),
        "account_id": [5500, 1000],
        "debit": [3600.00, 0],
        "credit": [0, 3600.00],
        "description": "test",
    })
    actual = pd.Series({5500: 3600.00})
    bva = budget_vs_actual(BUDGET, ACCOUNTS, actual, pd.Series(dtype=float))
    fc = forecast_year_end(BUDGET, ACCOUNTS, actual, months=6)

    write_charts(ledger, ACCOUNTS, BUDGET, bva, fc, pd.Timestamp("2025-07-01"), 6, tmp_path)

    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "budget_usage.png", "monthly_trend.png", "year_end_forecast.png"]
