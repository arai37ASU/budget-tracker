"""Budget vs actual, encumbrances, and the year-end forecast.

Terms:
- actual: money already spent, from the ledger (debits minus credits on
  an expense account, so a refund lowers it)
- encumbrance: money promised on an open purchase order but not yet paid.
  It is not spent yet, but it is no longer available either.
- committed: actual + encumbrances
- remaining: budget - committed
"""

import numpy as np
import pandas as pd

MONTHS_IN_YEAR = 12
NEAR_LIMIT_PERCENT = 90


def actual_spending(ledger, accounts):
    """Net spending (debits minus credits) for each expense account."""
    expense_ids = accounts.loc[accounts["account_type"] == "Expense", "account_id"]
    expenses = ledger[ledger["account_id"].isin(expense_ids)]
    net = expenses["debit"] - expenses["credit"]
    return net.groupby(expenses["account_id"]).sum().round(2).rename("actual")


def encumbrances_by_account(purchase_orders):
    """Total open purchase order amount for each account."""
    return purchase_orders.groupby("account_id")["open_amount"].sum().round(2).rename("encumbered")


def budget_vs_actual(budget, accounts, actual, encumbered):
    """One row per budgeted account: budget, actual, encumbered, remaining, percent used."""
    report = budget[["account_id", "annual_budget"]].merge(
        accounts[["account_id", "account_name"]], on="account_id", how="left")
    report["actual"] = report["account_id"].map(actual).fillna(0.0)
    report["encumbered"] = report["account_id"].map(encumbered).fillna(0.0)
    report["committed"] = (report["actual"] + report["encumbered"]).round(2)
    report["remaining"] = (report["annual_budget"] - report["committed"]).round(2)
    # A zero budget would divide by zero, so leave its percentage blank.
    safe_budget = report["annual_budget"].replace(0, np.nan)
    report["percent_used"] = (report["committed"] / safe_budget * 100).round(1)
    report["status"] = np.select(
        [report["committed"] > report["annual_budget"],
         report["percent_used"] >= NEAR_LIMIT_PERCENT],
        ["Over budget", "Near limit"],
        default="Within budget",
    )
    columns = ["account_id", "account_name", "annual_budget", "actual", "encumbered",
               "committed", "remaining", "percent_used", "status"]
    return report[columns]


def months_elapsed(fiscal_year_start, as_of):
    """Whole months from the fiscal year start through the as-of month, inclusive."""
    months = (as_of.year - fiscal_year_start.year) * 12 + as_of.month - fiscal_year_start.month + 1
    if not 1 <= months <= MONTHS_IN_YEAR:
        raise ValueError(f"as-of date {as_of:%Y-%m-%d} is outside the fiscal year "
                         f"starting {fiscal_year_start:%Y-%m-%d}")
    return months


def forecast_year_end(budget, accounts, actual, months):
    """Project each account's full-year spending from its average monthly spend so far.

    projected = (actual / months elapsed) * 12
    An account is flagged when its projection is above its annual budget.
    """
    forecast = budget[["account_id", "annual_budget"]].merge(
        accounts[["account_id", "account_name"]], on="account_id", how="left")
    forecast["actual_to_date"] = forecast["account_id"].map(actual).fillna(0.0)
    forecast["months_elapsed"] = months
    forecast["average_monthly"] = (forecast["actual_to_date"] / months).round(2)
    forecast["projected_year_end"] = (forecast["actual_to_date"] / months * MONTHS_IN_YEAR).round(2)
    forecast["projected_variance"] = (forecast["annual_budget"] - forecast["projected_year_end"]).round(2)
    forecast["projected_overspend"] = forecast["projected_year_end"] > forecast["annual_budget"]
    columns = ["account_id", "account_name", "annual_budget", "actual_to_date", "months_elapsed",
               "average_monthly", "projected_year_end", "projected_variance", "projected_overspend"]
    return forecast[columns]
