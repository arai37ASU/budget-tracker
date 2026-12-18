# budget-tracker

A small financial reporting tool for one department's fiscal year. It reads a
chart of accounts, an annual budget, a double-entry general ledger and a list
of open purchase orders, then:

- checks that every transaction balances (debits equal credits) and flags the ones that don't
- builds a trial balance
- compares spending plus open purchase orders (encumbrances) to budget, with remaining balance and percent used
- forecasts year-end spending from the average monthly spend and flags accounts on pace to overspend
- writes the results to CSV files in `output/`

The sample data is generated, not real. It is set up like a university or
state agency department: fiscal year 2026 runs July 1, 2025 to June 30, 2026,
and the reports are run at the end of December, six months in.

## Project layout

```
budget-tracker/
├── data/                      input CSVs (made by generate_data.py)
├── output/                    reports (made by report.py)
├── src/
│   ├── config.py              file paths, fiscal year, as-of date
│   ├── generate_data.py       creates the sample data
│   ├── ledger.py              double-entry checks and trial balance
│   ├── budget.py              budget vs actual, encumbrances, forecast
│   └── report.py              runs everything and writes the reports
├── tests/                     pytest tests
├── pytest.ini
└── requirements.txt
```

## How to run

Requires Python 3.10 or later.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python src/generate_data.py   # writes data/*.csv
python src/report.py          # writes output/*.csv
pytest                        # 14 tests
```

## Input data

| File | Columns | What it is |
|---|---|---|
| `chart_of_accounts.csv` | account_id, account_name, account_type | 12 accounts: cash, accounts payable, fund balance, appropriation revenue and 8 expense accounts |
| `budget.csv` | fiscal_year, account_id, annual_budget | approved budget for each expense account |
| `ledger.csv` | transaction_id, date, account_id, debit, credit, description | one row per journal line; a transaction has two or more lines |
| `open_purchase_orders.csv` | po_number, account_id, vendor, description, order_date, open_amount | orders placed but not yet paid |

The ledger includes monthly payroll (one transaction with salary and benefit
debits and a single cash credit), contract invoices booked to accounts payable
and paid the next month, routine purchases, and a travel refund. Two
transactions contain deliberate keying mistakes: a supplies purchase with the
digits transposed on the credit side (415.20 debited, 451.20 credited) and a
hotel charge whose credit line was never entered.

## Example output

```
$ python src/report.py
FY2026 reports as of 2025-12-31 (6 of 12 months)
Trial balance: debits 2,712,221.12, credits 2,710,973.12, difference 1,248.00
Unbalanced transactions: 2
Accounts over budget (incl. open POs): 1
Accounts projected to overspend: 2
Exceptions written: 5
Reports saved to .../budget-tracker/output
```

The trial balance is off by 1,248.00, which is the 1,284.00 missing credit
minus the 36.00 transposition error.

`output/budget_vs_actual.csv`

| account | budget | actual | encumbered | remaining | % used | status |
|---|---:|---:|---:|---:|---:|---|
| Salaries | 1,250,000 | 599,943.69 | 0 | 650,056.31 | 48.0 | Within budget |
| Benefits | 380,000 | 179,983.12 | 0 | 200,016.88 | 47.4 | Within budget |
| Software Licenses | 240,000 | 59,067.32 | 18,000 | 162,932.68 | 32.1 | Within budget |
| Computer Hardware | 150,000 | 49,257.54 | 105,000 | -4,257.54 | 102.8 | Over budget |
| Travel | 60,000 | 37,501.73 | 0 | 22,498.27 | 62.5 | Within budget |
| Training | 30,000 | 5,698.83 | 4,500 | 19,801.17 | 34.0 | Within budget |
| Office Supplies | 24,000 | 8,204.91 | 0 | 15,795.09 | 34.2 | Within budget |
| Contract Services | 300,000 | 166,192.65 | 45,000 | 88,807.35 | 70.4 | Within budget |

`output/year_end_forecast.csv` (accounts flagged)

| account | budget | actual to date | avg monthly | projected year-end | variance |
|---|---:|---:|---:|---:|---:|
| Travel | 60,000 | 37,501.73 | 6,250.29 | 75,003.46 | -15,003.46 |
| Contract Services | 300,000 | 166,192.65 | 27,698.78 | 332,385.30 | -32,385.30 |

`output/exceptions.csv`

| type | severity | reference | amount |
|---|---|---|---:|
| Unbalanced transaction | High | TXN-00064 | -36.00 |
| Unbalanced transaction | High | TXN-00071 | 1,284.00 |
| Over budget | High | 5400 | 4,257.54 |
| Projected overspend | Medium | 5500 | 15,003.46 |
| Projected overspend | Medium | 5800 | 32,385.30 |

Each exception also has a one-line description, for example
"Travel: at 6,250.29 a month, year-end spending reaches 75,003.46 against a
budget of 60,000.00."

The three account-level flags show three different situations. Hardware has
a normal spending pace but $105,000 of open orders put it over budget.
Travel and Contract Services are inside their budgets today but are spending
fast enough to exceed them by June.

## Design choices

**Balance is checked per transaction, not just overall.** Two mistakes in
opposite directions can cancel in the grand total while both transactions are
wrong. `ledger_is_balanced` fails if any single transaction is off, and a test
covers the offsetting case.

**Amounts are compared after rounding to cents.** Money is stored as floats,
and `0.10 + 0.20` is `0.30000000000000004` in floating point. Rounding the
difference to two decimals before comparing avoids false alarms. A larger
system would store integer cents or use `Decimal`.

**Unbalanced transactions stay in the trial balance but are left out of the
budget figures.** The trial balance should show the ledger as posted, so the
imbalance is visible there. Budget numbers use only balanced transactions, so
a half-entered charge cannot inflate or hide spending until someone fixes it.
Both bad transactions are listed in `exceptions.csv`. In a real accounting
system the posting step would reject them, but a reporting tool that reads
exported files has to handle them.

**Encumbrances count against the budget.** A purchase order is not spending
yet, but the money is promised. Committed = actual + encumbered, and remaining
and percent used are based on committed. This matches how public-sector and
university budget offices report available balance.

**The forecast uses spending only, not open orders.** Projected year-end is
`actual to date / months elapsed * 12`. Purchase orders are paid out of the
same future months the run rate already projects, so adding them would count
that spending twice. The two checks answer different questions: "have we
already promised more than we have?" and "at this pace, will we run out?"

**Known limits of a straight-line forecast.** It assumes spending is even
across the year. That works for payroll and monthly contracts. It misleads for
lumpy spending, such as an annual license renewal paid in July or travel that
peaks before a spring conference. Seasonal weights from prior years would be
the next improvement.

**Status thresholds.** An account is "Over budget" when committed spending is
above budget and "Near limit" at 90% or more. The 90% line is a common
early-warning point and is set in `budget.py` as `NEAR_LIMIT_PERCENT`.

**Plain functions over DataFrames.** Each step is a small function that takes
DataFrames and returns one. `report.py` is the only file that reads or writes
files, so the logic can be tested with tiny hand-built tables and no file I/O.

**Seeded data.** `generate_data.py` uses `numpy.random.default_rng(42)`, so
every run produces the same files and the example output above stays correct.
