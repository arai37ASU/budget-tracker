import numpy as np
import pandas as pd

NEAR_LIMIT_PCT = 90


def actual_spending(ledger, accounts):
    # debits minus credits, so a refund reduces spending
    expense_ids = accounts.loc[accounts["account_type"] == "Expense", "account_id"]
    expenses = ledger[ledger["account_id"].isin(expense_ids)]
    net = expenses["debit"] - expenses["credit"]
    return net.groupby(expenses["account_id"]).sum().round(2)


def encumbrances_by_account(purchase_orders):
    return purchase_orders.groupby("account_id")["open_amount"].sum().round(2)


def budget_lines(budget, accounts):
    df = budget.merge(accounts, on="account_id", how="left")
    return df[["account_id", "account_name", "annual_budget"]].copy()


def budget_vs_actual(budget, accounts, actual, encumbered):
    df = budget_lines(budget, accounts)
    df["actual"] = df["account_id"].map(actual).fillna(0.0)
    df["encumbered"] = df["account_id"].map(encumbered).fillna(0.0)

    # open POs aren't spent yet, but that money is already promised
    df["committed"] = (df["actual"] + df["encumbered"]).round(2)
    df["remaining"] = (df["annual_budget"] - df["committed"]).round(2)
    df["percent_used"] = (df["committed"] / df["annual_budget"].replace(0, np.nan) * 100).round(1)

    df["status"] = "Within budget"
    df.loc[df["percent_used"] >= NEAR_LIMIT_PCT, "status"] = "Near limit"
    df.loc[df["committed"] > df["annual_budget"], "status"] = "Over budget"

    return df[["account_id", "account_name", "annual_budget", "actual", "encumbered",
               "committed", "remaining", "percent_used", "status"]]


def months_elapsed(fy_start, as_of):
    months = (as_of.year - fy_start.year) * 12 + (as_of.month - fy_start.month) + 1
    if months < 1 or months > 12:
        raise ValueError(f"{as_of:%Y-%m-%d} is not in the fiscal year starting {fy_start:%Y-%m-%d}")
    return months


def forecast_year_end(budget, accounts, actual, months):
    # straight-line: average monthly spend so far * 12
    df = budget_lines(budget, accounts)
    df["actual_to_date"] = df["account_id"].map(actual).fillna(0.0)
    df["months_elapsed"] = months
    df["average_monthly"] = (df["actual_to_date"] / months).round(2)
    df["projected_year_end"] = (df["actual_to_date"] / months * 12).round(2)
    df["projected_variance"] = (df["annual_budget"] - df["projected_year_end"]).round(2)
    df["projected_overspend"] = df["projected_year_end"] > df["annual_budget"]
    return df
