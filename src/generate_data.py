"""Generate sample data for one department, July through December of FY2026.

Writes chart_of_accounts.csv, budget.csv, ledger.csv and
open_purchase_orders.csv to data/. Usage: python src/generate_data.py
"""

import numpy as np
import pandas as pd

from config import AS_OF_DATE, DATA_DIR, FISCAL_YEAR, FISCAL_YEAR_START

SEED = 42

CASH = 1000
AP = 2000
FUND_BALANCE = 3000
APPROPRIATION = 4000
SALARIES = 5100
BENEFITS = 5200
CONTRACTS = 5800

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

BUDGET = {
    5100: 1_250_000,
    5200: 380_000,
    5300: 240_000,
    5400: 150_000,
    5500: 60_000,
    5600: 30_000,
    5700: 24_000,
    5800: 300_000,
}

# account: (purchases per month, typical amount, descriptions)
PURCHASES = {
    5300: (2, 7000, ["Cloud storage subscription", "Analytics software seats",
                     "Ticketing system license", "Security scanning tool"]),
    5400: (1, 9000, ["Replacement laptops", "Monitors and docks", "Server memory upgrade"]),
    5500: (4, 1600, ["Conference airfare", "Hotel for site visit",
                     "Mileage reimbursement", "Conference registration"]),
    5600: (1, 1800, ["Online course licenses", "Certification exam fees", "Workshop registration"]),
    5700: (3, 550, ["Printer paper and toner", "Office chairs", "General office supplies"]),
}

PAYROLL = 100_000
BENEFIT_RATE = 0.30
CONTRACT_INVOICE = 27_500

PURCHASE_ORDERS = [
    ("PO-26-0141", 5400, "Summit Tech Supply", "Laptop refresh, 40 units", "2025-11-12", 62000.00),
    ("PO-26-0157", 5400, "Bluepeak Networks", "Network switches for building B", "2025-12-03", 43000.00),
    ("PO-26-0122", 5800, "Clearwater Security Group", "Security audit, phase 2", "2025-10-20", 45000.00),
    ("PO-26-0163", 5300, "Ledgerline Software", "Reporting tool annual renewal", "2025-12-15", 18000.00),
    ("PO-26-0118", 5600, "Harbor Learning", "Spring cloud training cohort", "2025-10-02", 4500.00),
]


def random_day(rng, month_start):
    day = int(rng.integers(0, month_start.days_in_month))
    return month_start + pd.Timedelta(days=day)


def make_transactions(rng):
    # each transaction is (date, description, [(account, debit, credit), ...])
    txns = []

    txns.append((FISCAL_YEAR_START, "Prior year fund balance carried forward",
                 [(CASH, 250000.00, 0), (FUND_BALANCE, 0, 250000.00)]))
    total_budget = float(sum(BUDGET.values()))
    txns.append((FISCAL_YEAR_START, f"FY{FISCAL_YEAR} budget appropriation",
                 [(CASH, total_budget, 0), (APPROPRIATION, 0, total_budget)]))

    for month in pd.date_range(FISCAL_YEAR_START, AS_OF_DATE, freq="MS"):
        label = month.strftime("%B %Y")

        salaries = round(PAYROLL * rng.normal(1.0, 0.01), 2)
        benefits = round(salaries * BENEFIT_RATE, 2)
        txns.append((month + pd.offsets.MonthEnd(0), f"Payroll {label}",
                     [(SALARIES, salaries, 0), (BENEFITS, benefits, 0),
                      (CASH, 0, round(salaries + benefits, 2))]))

        # contract is invoiced on the 20th and paid on the 10th of next month
        invoice = round(CONTRACT_INVOICE * rng.normal(1.0, 0.05), 2)
        txns.append((month + pd.Timedelta(days=19), f"IT support contract invoice {label}",
                     [(CONTRACTS, invoice, 0), (AP, 0, invoice)]))
        paid_on = month + pd.offsets.MonthBegin(1) + pd.Timedelta(days=9)
        if paid_on <= AS_OF_DATE:
            txns.append((paid_on, f"Payment of contract invoice {label}",
                         [(AP, invoice, 0), (CASH, 0, invoice)]))

        for account, (per_month, typical, descriptions) in PURCHASES.items():
            for _ in range(rng.poisson(per_month)):
                amount = round(max(rng.normal(typical, typical * 0.25), typical * 0.3), 2)
                txns.append((random_day(rng, month), str(rng.choice(descriptions)),
                             [(account, amount, 0), (CASH, 0, amount)]))

    txns.append((pd.Timestamp("2025-10-14"), "Refund of cancelled conference airfare",
                 [(CASH, 640.00, 0), (5500, 0, 640.00)]))

    # two bad entries for the checks to catch
    txns.append((pd.Timestamp("2025-11-18"), "General office supplies",
                 [(5700, 415.20, 0), (CASH, 0, 451.20)]))  # transposed digits
    txns.append((pd.Timestamp("2025-12-09"), "Hotel for site visit",
                 [(5500, 1284.00, 0)]))  # credit line missing
    return txns


def to_ledger(txns):
    txns = sorted(txns, key=lambda t: t[0])
    rows = []
    for i, (date, description, lines) in enumerate(txns, start=1):
        for account, debit, credit in lines:
            rows.append({
                "transaction_id": f"TXN-{i:05d}",
                "date": date.strftime("%Y-%m-%d"),
                "account_id": account,
                "debit": debit,
                "credit": credit,
                "description": description,
            })
    return pd.DataFrame(rows)


def main():
    rng = np.random.default_rng(SEED)
    DATA_DIR.mkdir(exist_ok=True)

    accounts = pd.DataFrame(CHART_OF_ACCOUNTS, columns=["account_id", "account_name", "account_type"])
    budget = pd.DataFrame({
        "fiscal_year": FISCAL_YEAR,
        "account_id": list(BUDGET.keys()),
        "annual_budget": [float(x) for x in BUDGET.values()],
    })
    pos = pd.DataFrame(PURCHASE_ORDERS, columns=["po_number", "account_id", "vendor",
                                                 "description", "order_date", "open_amount"])
    ledger = to_ledger(make_transactions(rng))

    accounts.to_csv(DATA_DIR / "chart_of_accounts.csv", index=False)
    budget.to_csv(DATA_DIR / "budget.csv", index=False)
    ledger.to_csv(DATA_DIR / "ledger.csv", index=False)
    pos.to_csv(DATA_DIR / "open_purchase_orders.csv", index=False)

    print(f"{ledger['transaction_id'].nunique()} transactions, {len(ledger)} ledger lines, "
          f"{len(pos)} open POs -> {DATA_DIR}")


if __name__ == "__main__":
    main()
