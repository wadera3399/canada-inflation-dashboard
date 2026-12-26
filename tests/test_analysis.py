import sqlite3
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import analysis  # noqa: E402


@pytest.fixture()
def db(tmp_path):
    """Small database with the same schema as the canada-cpi-etl project."""
    path = tmp_path / "cpi.db"
    geos = ["Canada", "Ontario", "Alberta"]
    products = ["All-items", "Food 4", "Shelter"]
    rows = []
    for gi, geo in enumerate(geos, 1):
        for pi, prod in enumerate(products, 1):
            for i, month in enumerate(pd.date_range("2023-01-01", "2024-12-01", freq="MS")):
                value = 100.0 + i * (1 + 0.1 * gi)   # steady growth
                rows.append((month.strftime("%Y-%m-%d"), gi, pi, value))
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE dim_geography (geography_id INT, geography TEXT)")
        conn.execute("CREATE TABLE dim_product (product_id INT, product TEXT)")
        conn.execute("CREATE TABLE fact_cpi (ref_date TEXT, geography_id INT, product_id INT, cpi_value REAL)")
        conn.executemany("INSERT INTO dim_geography VALUES (?,?)", list(enumerate(geos, 1)))
        conn.executemany("INSERT INTO dim_product VALUES (?,?)", list(enumerate(products, 1)))
        conn.executemany("INSERT INTO fact_cpi VALUES (?,?,?,?)", rows)
    return path


def test_clean_label_removes_footnotes():
    assert analysis.clean_label("Food 4") == "Food"
    assert analysis.clean_label("Shelter [5]") == "Shelter"
    assert analysis.clean_label(" All-items ") == "All-items"


def test_yoy_is_matched_by_date(db):
    infl = analysis.add_inflation(analysis.load_cpi(db))
    row = infl[(infl.geography == "Canada") & (infl["product"] == "All-items")
               & (infl.ref_date == "2024-12-01")].iloc[0]
    # Canada: value = 100 + i*1.1 ; Dec 2024 is i=23, Dec 2023 is i=11
    expected = ((100 + 23 * 1.1) / (100 + 11 * 1.1) - 1) * 100
    assert row.yoy_pct == pytest.approx(expected, abs=0.01)
    first_year = infl[infl.ref_date < "2024-01-01"]
    assert first_year["yoy_pct"].isna().all()      # no prior year available


def test_gap_in_dates_gives_null_not_wrong_value(db):
    df = analysis.load_cpi(db)
    df = df[df.ref_date != "2023-12-01"]            # remove one month
    infl = analysis.add_inflation(df)
    row = infl[(infl.geography == "Canada") & (infl["product"] == "All-items")
               & (infl.ref_date == "2024-12-01")].iloc[0]
    assert pd.isna(row.yoy_pct)


def test_full_run_writes_outputs(db, tmp_path):
    out = tmp_path / "out"
    assert analysis.main(["--db", str(db), "--out", str(out), "--start-year", "2023"]) == 0
    for name in ["canada_all_items_monthly.csv", "province_latest.csv", "product_groups_latest.csv",
                 "summary.md", "canada_inflation_trend.png", "inflation_by_province.png"]:
        assert (out / name).exists(), name
    summary = (out / "summary.md").read_text()
    assert "Highest province: **Alberta**" in summary or "Highest province: **Ontario**" in summary
