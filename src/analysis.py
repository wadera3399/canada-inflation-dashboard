"""Canada inflation analysis: builds BI-ready CSV files, charts and a summary
from the SQLite database created by the canada-cpi-etl project.

Usage:
    python src/analysis.py --db ../canada-cpi-etl/data/processed/cpi.db
"""
from __future__ import annotations

import argparse
import re
import sqlite3
import textwrap
from contextlib import closing
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

PROVINCES = [
    "Newfoundland and Labrador", "Prince Edward Island", "Nova Scotia",
    "New Brunswick", "Quebec", "Ontario", "Manitoba", "Saskatchewan",
    "Alberta", "British Columbia",
]
MAJOR_GROUPS = [
    "Food", "Shelter", "Household operations, furnishings and equipment",
    "Clothing and footwear", "Transportation", "Health and personal care",
    "Recreation, education and reading",
    "Alcoholic beverages, tobacco products and recreational cannabis",
]
ALL_ITEMS = "All-items"


def clean_label(text: str) -> str:
    """Remove footnote markers such as 'Food 4' or 'Shelter [5]' from a label."""
    text = re.sub(r"\s*\[\d+\]$", "", str(text).strip())
    return re.sub(r"\s+\d+(,\d+)*$", "", text).strip()


def load_cpi(db_path: Path) -> pd.DataFrame:
    query = """
        SELECT f.ref_date, g.geography, p.product, f.cpi_value
        FROM fact_cpi f
        JOIN dim_geography g ON g.geography_id = f.geography_id
        JOIN dim_product   p ON p.product_id   = f.product_id
    """
    with closing(sqlite3.connect(db_path)) as conn:
        df = pd.read_sql(query, conn, parse_dates=["ref_date"])
    df["geography"] = df["geography"].map(clean_label)
    df["product"] = df["product"].map(clean_label)
    return df


def add_inflation(df: pd.DataFrame) -> pd.DataFrame:
    """Add 12-month (yoy_pct) and 1-month (mom_pct) changes, matched by date."""
    keys = ["geography", "product"]
    out = df.copy()
    for months, name in ((12, "yoy_pct"), (1, "mom_pct")):
        prev = df[keys + ["ref_date", "cpi_value"]].copy()
        prev["ref_date"] = prev["ref_date"] + pd.DateOffset(months=months)
        prev = prev.rename(columns={"cpi_value": "cpi_prev"})
        out = out.merge(prev, on=keys + ["ref_date"], how="left")
        out[name] = ((out["cpi_value"] / out["cpi_prev"] - 1) * 100).round(2)
        out = out.drop(columns="cpi_prev")
    return out.sort_values(keys + ["ref_date"]).reset_index(drop=True)


def build_tables(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    infl = add_inflation(df)
    latest = infl["ref_date"].max()

    canada = infl[(infl.geography == "Canada") & (infl["product"] == ALL_ITEMS)]
    provinces = infl[infl.geography.isin(PROVINCES) & (infl["product"] == ALL_ITEMS)]
    groups = infl[(infl.geography == "Canada") & infl["product"].isin(MAJOR_GROUPS)]

    return {
        "canada_all_items_monthly": canada,
        "province_all_items_monthly": provinces,
        "product_groups_monthly": groups,
        "province_latest": provinces[provinces.ref_date == latest]
        .sort_values("yoy_pct", ascending=False),
        "product_groups_latest": groups[groups.ref_date == latest]
        .sort_values("yoy_pct", ascending=False),
    }


def draw_charts(tables: dict[str, pd.DataFrame], out_dir: Path) -> None:
    canada = tables["canada_all_items_monthly"].dropna(subset=["yoy_pct"])
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(canada["ref_date"], canada["yoy_pct"], color="#1f4e79", linewidth=2)
    ax.axhline(2, color="#c0392b", linestyle="--", linewidth=1, label="2% target")
    ax.set_title("Canada: year-over-year inflation (all-items CPI)")
    ax.set_ylabel("12-month change (%)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_dir / "canada_inflation_trend.png", dpi=150)
    plt.close(fig)

    for key, title, fname in (
        ("province_latest", "Inflation by province", "inflation_by_province.png"),
        ("product_groups_latest", "Inflation by product group (Canada)", "inflation_by_group.png"),
    ):
        data = tables[key].dropna(subset=["yoy_pct"]).sort_values("yoy_pct")
        if data.empty:
            continue
        label_col = "geography" if key == "province_latest" else "product"
        fig, ax = plt.subplots(figsize=(9, 5.2))
        labels = data[label_col].map(lambda t: textwrap.fill(t, 34))
        ax.barh(labels, data["yoy_pct"], color="#1f4e79")
        month = data["ref_date"].iloc[0].strftime("%B %Y")
        ax.set_title(f"{title}, 12-month change, {month}")
        ax.set_xlabel("%")
        ax.grid(axis="x", alpha=0.3)
        fig.tight_layout()
        fig.savefig(out_dir / fname, dpi=150)
        plt.close(fig)


def write_summary(tables: dict[str, pd.DataFrame], path: Path) -> None:
    prov = tables["province_latest"].dropna(subset=["yoy_pct"])
    grp = tables["product_groups_latest"].dropna(subset=["yoy_pct"])
    canada = tables["canada_all_items_monthly"].dropna(subset=["yoy_pct"])
    lines = ["# Key findings (generated)", ""]
    if not canada.empty:
        last = canada.iloc[-1]
        peak = canada.loc[canada["yoy_pct"].idxmax()]
        lines += [
            f"- Latest month: **{last.ref_date:%B %Y}**. Canada all-items inflation: **{last.yoy_pct:.1f}%** year over year.",
            f"- Highest year-over-year rate in the data: **{peak.yoy_pct:.1f}%** in {peak.ref_date:%B %Y}.",
        ]
    if not prov.empty:
        hi, lo = prov.iloc[0], prov.iloc[-1]
        lines.append(f"- Highest province: **{hi.geography}** ({hi.yoy_pct:.1f}%). Lowest: **{lo.geography}** ({lo.yoy_pct:.1f}%).")
    if not grp.empty:
        hi, lo = grp.iloc[0], grp.iloc[-1]
        lines.append(f"- Fastest-rising group: **{hi['product']}** ({hi.yoy_pct:.1f}%). Slowest: **{lo['product']}** ({lo.yoy_pct:.1f}%).")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CPI analysis and BI exports")
    parser.add_argument("--db", type=Path, required=True, help="path to cpi.db")
    parser.add_argument("--out", type=Path, default=ROOT / "output")
    parser.add_argument("--start-year", type=int, default=2015)
    args = parser.parse_args(argv)

    args.out.mkdir(parents=True, exist_ok=True)
    df = load_cpi(args.db)
    tables = build_tables(df)
    for name, table in tables.items():
        table[table["ref_date"].dt.year >= args.start_year].assign(
            ref_date=lambda t: t["ref_date"].dt.strftime("%Y-%m-%d")
        ).to_csv(args.out / f"{name}.csv", index=False)
    draw_charts(tables, args.out)
    write_summary(tables, args.out / "summary.md")
    print(f"Wrote files to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
