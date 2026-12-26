# Build the dashboard in Power BI (about 45 minutes)

Run the analysis first so the CSV files exist in `output/`:

```powershell
python src/analysis.py --db ..\canada-cpi-etl\data\processed\cpi.db
```

## 1. Load the data
1. Power BI Desktop > **Get data > Text/CSV**.
2. Load these files from `output/`: `canada_all_items_monthly.csv`, `province_all_items_monthly.csv`, `product_groups_monthly.csv`.
3. In **Power Query**, set `ref_date` to type **Date** and `cpi_value`, `yoy_pct`, `mom_pct` to **Decimal number**. Click **Close & Apply**.

## 2. Add a date table and measures
**Modeling > New table:**
```DAX
Calendar = CALENDAR(MIN(province_all_items_monthly[ref_date]), MAX(province_all_items_monthly[ref_date]))
```
Relate `Calendar[Date]` to each table's `ref_date` (many-to-one).

**New measures:**
```DAX
Latest Month = MAX(province_all_items_monthly[ref_date])

Latest YoY % =
CALCULATE(
    AVERAGE(province_all_items_monthly[yoy_pct]),
    province_all_items_monthly[ref_date] = [Latest Month]
)

Canada YoY % =
CALCULATE(
    AVERAGE(canada_all_items_monthly[yoy_pct]),
    canada_all_items_monthly[ref_date] = MAX(canada_all_items_monthly[ref_date])
)
```

## 3. Build one page
| Visual | Fields |
|---|---|
| **Card** | `Canada YoY %`, title "Canada inflation, latest month" |
| **Line chart** | X: `canada_all_items_monthly[ref_date]`, Y: `yoy_pct`, add a constant line at 2 |
| **Filled map or bar chart** | Location/axis: `province_all_items_monthly[geography]`, value: `Latest YoY %` |
| **Bar chart** | Axis: `product_groups_monthly[product]`, value: `yoy_pct`, filter to the latest month |
| **Slicer** | `Calendar[Date]` (between) and `province_all_items_monthly[geography]` |

Tips: use one blue colour palette, put the card top left, add titles that state the finding, and keep the page to 5 visuals.

## 4. Publish
1. Take a screenshot of the finished page and save it as `docs/dashboard.png`.
2. Add it to the README under "Dashboard".
3. Optional: **File > Publish to web** (only with public data like this) and add the link to the README.

## Tableau Public alternative
Connect to the same CSV files, create a calculated field if needed, build the same 4 charts on a dashboard, and publish to Tableau Public (free). Add the public link to the README and your CV.
