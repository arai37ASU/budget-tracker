# budget-tracker

A small reporting tool for a department budget. It takes a chart of accounts,
an annual budget, a general ledger and a list of open purchase orders, and
produces a trial balance, a budget vs actual report, a year-end forecast and a
list of exceptions.

The data is generated. It's modeled on a university department: fiscal year
2026 runs July 2025 to June 2026, and the reports are run at the end of
December, halfway through the year.

## Running it

Needs Python 3.10+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python src/generate_data.py
python src/report.py
pytest
```

`generate_data.py` writes four CSVs to `data/`. `report.py` writes four
reports to `output/` and three charts to `output/charts/`.

## Files

- `src/config.py`: paths, fiscal year start, as-of date
- `src/generate_data.py`: builds the sample data (seeded, so it's the same every run)
- `src/ledger.py`: double-entry checks and the trial balance
- `src/budget.py`: budget vs actual, encumbrances, forecast
- `src/report.py`: loads the data, runs everything, writes the CSVs
- `src/charts.py`: matplotlib charts saved as PNGs
- `tests/`: 15 pytest tests

The input files:

- `chart_of_accounts.csv`: account_id, account_name, account_type
- `budget.csv`: fiscal_year, account_id, annual_budget
- `ledger.csv`: transaction_id, date, account_id, debit, credit, description (one row per line, so a transaction has 2+ rows)
- `open_purchase_orders.csv`: po_number, account_id, vendor, description, order_date, open_amount

The ledger has monthly payroll, a support contract that's invoiced into
accounts payable and paid the following month, everyday purchases, and one
refund. I also put two mistakes in on purpose. One is a supplies purchase
where the credit was keyed as 451.20 instead of 415.20. The other is a hotel
charge with no credit line at all.

## Charts

How much of each budget is already used up, split into money spent and money
on order. The dashed line is how far into the year we are.

![Budget committed so far](output/charts/budget_usage.png)

Where each account ends up in June if it keeps spending at its current
monthly average.

![Year-end forecast](output/charts/year_end_forecast.png)

The two accounts on pace to overspend, month by month. Travel has been ahead
of an even pace since July. Contract services is only slightly ahead, but the
gap adds up to about $32k by year end.

![Monthly trend](output/charts/monthly_trend.png)

## Example output

```
$ python src/report.py
FY2026 as of 2025-12-31 (6 months)
Trial balance: debits 2,712,221.12  credits 2,710,973.12  diff 1,248.00
Unbalanced transactions: 2
Over budget: 1
Projected to overspend: 2
Wrote 4 reports to .../budget-tracker/output
```

The 1,248.00 difference is the missing 1,284.00 credit minus the 36.00 typo.

budget_vs_actual.csv:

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

exceptions.csv:

```
exception_type,severity,reference,description,amount
Unbalanced transaction,High,TXN-00064,"General office supplies on 2025-11-18: debits 415.20, credits 451.20",-36.0
Unbalanced transaction,High,TXN-00071,"Hotel for site visit on 2025-12-09: debits 1284.00, credits 0.00",1284.0
Over budget,High,5400,Computer Hardware is at 102.8% including open POs,4257.54
Projected overspend,Medium,5500,Travel projected at 75003.46 vs budget 60000.00,15003.46
Projected overspend,Medium,5800,Contract Services projected at 332385.30 vs budget 300000.00,32385.3
```

Hardware is spending at a normal pace, but $105k of laptops and switches are
on order and haven't been paid yet, which puts it over. Travel and contract
services are fine today and will run out before June if nothing changes.

## Design notes

Balance is checked per transaction. Checking only total debits against total
credits misses two errors that go in opposite directions, and there's a test
for that case.

Amounts are rounded to cents before comparing, because floats don't add up
exactly (0.1 + 0.2 != 0.3). For a real system I'd store integer cents or use
`Decimal`, but rounding is enough at this size.

Unbalanced transactions stay in the trial balance and are left out of the
budget numbers. I wanted the trial balance to show what was actually posted,
imbalance included. For the budget, though, a half-entered charge shouldn't
count until someone fixes it. A real accounting system would refuse to post
these in the first place, but a tool that reads exported files can't assume
that.

Open purchase orders count against the budget. The money isn't spent yet but
it's promised, which is how university and government budget offices report
available balance. So committed = actual + encumbered, and remaining and
percent used are based on committed.

The forecast leaves purchase orders out. It's just actual / months elapsed *
12. Those POs will be paid during the same months the forecast is already
projecting, so adding them would count the money twice.

The forecast is a straight line, so it only works for spending that's roughly
even month to month, like payroll. Something like an annual license paid every
July would throw it off. Using last year's monthly pattern would fix that if
there were prior-year data.

An account is marked "Near limit" at 90% committed. That's a judgment call and
it's set in `budget.py`.

`report.py` is the only file that reads or writes files. Everything else
takes DataFrames and returns DataFrames, which is why the tests can use small
hand-made tables.
