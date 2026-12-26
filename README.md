# Canada Inflation Dashboard

![tests](https://github.com/wadera3399/canada-inflation-dashboard/actions/workflows/tests.yml/badge.svg)

A business intelligence project that turns Statistics Canada's Consumer Price Index (CPI) data into **inflation insights, charts and a Power BI / Tableau dashboard**.
It reads the SQLite database built by my [canada-cpi-etl](https://github.com/wadera3399/canada-cpi-etl) pipeline.

## Questions answered

- How has Canada's year-over-year inflation moved since 2015, and how far is it from the 2% target?
- Which provinces have the highest and lowest inflation right now?
- Which product groups (food, shelter, transportation...) are rising fastest?

## What it does

1. Reads the star schema (`fact_cpi`, `dim_geography`, `dim_product`).
2. Cleans category labels (removes footnote numbers such as `Food 4`).
3. Calculates 12-month and 1-month inflation, **matching on dates** so a missing month gives a null instead of a wrong value.
4. Exports BI-ready CSV files to `output/`.
5. Draws charts and writes a generated summary of key findings (`output/summary.md`).

## How to run

```bash
git clone https://github.com/wadera3399/canada-inflation-dashboard.git
cd canada-inflation-dashboard
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# first run the canada-cpi-etl project to create cpi.db, then:
python src/analysis.py --db ../canada-cpi-etl/data/processed/cpi.db
pytest
```

Build the dashboard from the CSV files with [docs/power_bi_guide.md](docs/power_bi_guide.md).

## Dashboard

> ![Dashboard](docs/dashboard.png)

## Key findings

> - Latest month: **November 2026**. Canada all-items inflation: **2.4%** year over year.
- Highest year-over-year rate in the data: **12.9%** in July 1981.
- Highest province: **Nova Scotia** (4.7%). Lowest: **British Columbia** (1.8%).
- Fastest-rising group: **Transportation** (5.5%). Slowest: **Household operations, furnishings and equipment** (0.5%).

![Canada inflation trend](output/canada_inflation_trend.png)

## Tests

pytest checks the label cleaning, the year-over-year calculation (including a gap in dates) and the full run, on small made-up data.

## Tools

Python (pandas, matplotlib, sqlite3) · SQL · Power BI / Tableau · pytest · GitHub Actions

## Data

Statistics Canada, Table 18-10-0004-01, Consumer Price Index, monthly, not seasonally adjusted. Contains information licensed under the [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/reference/licence).

## Author

Mohsin Javed - [LinkedIn](https://www.linkedin.com/in/mohsin-javed-aaa806150)
