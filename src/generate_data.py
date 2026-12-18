"""Create sample CSV data for one department's fiscal year.

The numbers are made up, but the shape follows how a university or
government department books its money:

- chart_of_accounts.csv  every account and its type
- budget.csv             the approved annual budget for each expense account
- ledger.csv             double-entry journal lines (one row per debit or credit)
- open_purchase_orders.csv  orders placed but not yet paid (encumbrances)

Two deliberate data-entry mistakes are added to the ledger so the
validation and exception reports have something real to find.

Run from the project root:  python src/generate_data.py
"""

import numpy as np
import pandas as pd

from config import AS_OF_DATE, DATA_DIR, FISCAL_YEAR, FISCAL_YEAR_START

SEED = 42  # fixed so every run produces the same files

CASH = 1000
ACCOUNTS_PAYABLE = 2000
FUND_BALANCE = 3000
APPROPRIATION = 4000
SALARIES = 5100
BENEFITS = 5200

CHART_OF_ACCOUNTS = [
    (1000, "Cash", "Asset"),
    (2000, "Accounts Payable", "Liability"),
    (3000, "Fund Balance", "Equity"),
    (4000, "Budget Appropriation", "Revenue"),
    (5100, "Salaries", "Expense"),
    (5200, "Benefits", "Expense"),
    (5300, "Software Licenses", "Expense"),
    (5400, "Computer Hardware", "Expense"),
    (5500, "Travel", "Expense"),
    (5600, "Training", "Expense"),
    (5700, "Office Supplies", "Expense"),
    (5800, "Contract Services", "Expense"),
]

ANNUAL_BUDGET = {
    5100: 1_250_000,
    5200: 380_000,
    5300: 240_000,
    5400: 150_000,
    5500: 60_000,
    5600: 30_000,
    5700: 24_000,
    5800: 300_000,
}

# Ordinary purchases paid straight from cash:
# account -> (average purchases per month, average amount, descriptions)
ROUTINE_SPENDING = {
    5300: (2, 7_000, ["Cloud storage subscription", "Analytics software seats",
                      "Ticketing system license", "Security scanning tool"]),
    5400: (1, 9_000, ["Replacement laptops", "Monitors and docks",
                      "Server memory upgrade"]),
    5500: (4, 1_600, ["Conference airfare", "Hotel for site visit",
                      "Mileage reimbursement", "Conference registration"]),
    5600: (1, 1_800, ["Online course licenses", "Certification exam fees",
                      "Workshop registration"]),
    5700: (3, 550, ["Printer paper and toner", "Office chairs",
                    "General office supplies"]),
}

MONTHLY_PAYROLL = 100_000
BENEFIT_RATE = 0.30
MONTHLY_CONTRACT_INVOICE = 27_500

OPEN_PURCHASE_ORDERS = [
    ("PO-26-0141", 5400, "Summit Tech Supply", "Laptop refresh, 40 units", "2025-11-12", 62_000.00),
    ("PO-26-0157", 5400, "Bluepeak Networks", "Network switches for building B", "2025-12-03", 43_000.00),
    ("PO-26-0122", 5800, "Clearwater Security Group", "Security audit, phase 2", "2025-10-20", 45_000.00),
    ("PO-26-0163", 5300, "Ledgerline Software", "Reporting tool annual renewal", "2025-12-15", 18_000.00),
    ("PO-26-0118", 5600, "Harbor Learning", "Spring cloud training cohort", "2025-10-02", 4_500.00),
]


def random_day(rng, month_start):
    """A random date inside the month that starts on month_start."""
    day = int(rng.integers(1, month_start.days_in_month + 1))
    return month_start + pd.Timedelta(days=day - 1)


def build_transactions(rng):
    """Return a list of (date, description, lines) for the fiscal year so far.

    Each line is (account_id, debit, credit). Every transaction built here
    balances: its debits add up to its credits.
    """
    transactions = []
    months = pd.date_range(FISCAL_YEAR_START, AS_OF_DATE, freq="MS")

    # Opening entries: last year's carryover and this year's budget money.
    transactions.append((FISCAL_YEAR_START, "Prior year fund balance carried forward",
                         [(CASH, 250_000.00, 0), (FUND_BALANCE, 0, 250_000.00)]))
    appropriation = float(sum(ANNUAL_BUDGET.values()))
    transactions.append((FISCAL_YEAR_START, f"FY{FISCAL_YEAR} budget appropriation",
                         [(CASH, appropriation, 0), (APPROPRIATION, 0, appropriation)]))

    for month in months:
        month_name = month.strftime("%B %Y")
        month_end = month + pd.offsets.MonthEnd(0)

        # Payroll: one transaction with three lines (two debits, one credit).
        salaries = round(MONTHLY_PAYROLL * rng.normal(1.0, 0.01), 2)
        benefits = round(salaries * BENEFIT_RATE, 2)
        transactions.append((month_end, f"Payroll {month_name}",
                             [(SALARIES, salaries, 0), (BENEFITS, benefits, 0),
                              (CASH, 0, round(salaries + benefits, 2))]))

        # Contract services are invoiced on the 20th (booked to accounts
        # payable) and paid on the 10th of the next month.
        invoice = round(MONTHLY_CONTRACT_INVOICE * rng.normal(1.0, 0.05), 2)
        transactions.append((month + pd.Timedelta(days=19), f"IT support contract invoice {month_name}",
                             [(5800, invoice, 0), (ACCOUNTS_PAYABLE, 0, invoice)]))
        payment_date = month + pd.offsets.MonthBegin(1) + pd.Timedelta(days=9)
        if payment_date <= AS_OF_DATE:
            transactions.append((payment_date, f"Payment of contract invoice {month_name}",
                                 [(ACCOUNTS_PAYABLE, invoice, 0), (CASH, 0, invoice)]))

        for account_id, (per_month, average, descriptions) in ROUTINE_SPENDING.items():
            for _ in range(rng.poisson(per_month)):
                amount = round(max(rng.normal(average, average * 0.25), average * 0.3), 2)
                transactions.append((random_day(rng, month), str(rng.choice(descriptions)),
                                     [(account_id, amount, 0), (CASH, 0, amount)]))

    # A returned airline ticket: a credit to an expense account lowers spending.
    transactions.append((pd.Timestamp("2025-10-14"), "Refund of cancelled conference airfare",
                         [(CASH, 640.00, 0), (5500, 0, 640.00)]))
    return transactions


def add_data_entry_errors(transactions):
    """Add two unbalanced transactions of the kind a clerk might key in."""
    # Digits transposed: 415.20 debited, 451.20 credited.
    transactions.append((pd.Timestamp("2025-11-18"), "General office supplies",
                         [(5700, 415.20, 0), (CASH, 0, 451.20)]))
    # The credit line was never entered.
    transactions.append((pd.Timestamp("2025-12-09"), "Hotel for site visit",
                         [(5500, 1_284.00, 0)]))


def to_ledger(transactions):
    """Flatten transactions into one row per line, sorted by date."""
    transactions = sorted(transactions, key=lambda t: t[0])  # stable: keeps same-day order
    rows = []
    for number, (when, description, lines) in enumerate(transactions, start=1):
        for account_id, debit, credit in lines:
            rows.append({
                "transaction_id": f"TXN-{number:05d}",
                "date": when.strftime("%Y-%m-%d"),
                "account_id": account_id,
                "debit": debit,
                "credit": credit,
                "description": description,
            })
    return pd.DataFrame(rows)


def main():
    rng = np.random.default_rng(SEED)
    DATA_DIR.mkdir(exist_ok=True)

    accounts = pd.DataFrame(CHART_OF_ACCOUNTS, columns=["account_id", "account_name", "account_type"])
    budget = pd.DataFrame({"fiscal_year": FISCAL_YEAR,
                           "account_id": list(ANNUAL_BUDGET),
                           "annual_budget": [float(v) for v in ANNUAL_BUDGET.values()]})
    purchase_orders = pd.DataFrame(OPEN_PURCHASE_ORDERS, columns=[
        "po_number", "account_id", "vendor", "description", "order_date", "open_amount"])

    transactions = build_transactions(rng)
    add_data_entry_errors(transactions)
    ledger = to_ledger(transactions)

    accounts.to_csv(DATA_DIR / "chart_of_accounts.csv", index=False)
    budget.to_csv(DATA_DIR / "budget.csv", index=False)
    ledger.to_csv(DATA_DIR / "ledger.csv", index=False)
    purchase_orders.to_csv(DATA_DIR / "open_purchase_orders.csv", index=False)

    print(f"Wrote {len(accounts)} accounts, {len(budget)} budget lines, "
          f"{ledger['transaction_id'].nunique()} transactions ({len(ledger)} ledger lines) "
          f"and {len(purchase_orders)} open purchase orders to {DATA_DIR}")


if __name__ == "__main__":
    main()
