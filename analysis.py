"""Reproduces every number cited in BUSINESS_ANSWERS.md.

Usage: python analysis.py
"""
import numpy as np
import pandas as pd

pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 40)

RAW = pd.read_csv("data/inventory_movements.csv")
SIGN = {"Inbound": 1, "Return": 1, "Outbound": -1, "Transfer": -1}  # Adjustment: unsigned, unusable


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.drop_duplicates().copy()  # 15 exact duplicate rows
    df["disc"] = df.status.eq("Discrepancy")
    df["month"] = pd.to_datetime(df.movement_date, errors="coerce").dt.to_period("M")
    sign = df.movement_type.map(SIGN)
    checkable = sign.notna() & df.stock_after.notna()
    df["math_err"] = np.where(checkable, (df.stock_before + sign * df.quantity - df.stock_after).abs() > 0.01, np.nan)
    return df


def q1(df):
    print("\n=== Q1: discrepancy rate by warehouse ===")
    print(df.groupby(["warehouse_id", "warehouse_city"]).agg(
        n=("disc", "size"), disc_pct=("disc", lambda s: s.mean() * 100)).round(1).sort_values("disc_pct", ascending=False))
    print("\ndisc % by warehouse x movement type:")
    print((df.pivot_table(index="warehouse_id", columns="movement_type", values="disc", aggfunc="mean") * 100).round(1))
    print("\ndisc % by month per warehouse:")
    print((df.pivot_table(index="month", columns="warehouse_id", values="disc", aggfunc="mean") * 100).round(1))
    print("\nindependent check — stock-equation error rate by warehouse:")
    print(df.groupby("warehouse_id").math_err.mean().mul(100).round(1))


def q2(df):
    print("\n=== Q2: unit cost vs quantity across suppliers ===")
    s = df[df.supplier_id.notna()]
    print("overall corr(cost, qty):", round(s.unit_cost.corr(s.quantity), 3))
    g = s.groupby("supplier_id").agg(
        n=("unit_cost", "size"), cost_median=("unit_cost", "median"),
        corr=("unit_cost", lambda x: x.corr(s.loc[x.index, "quantity"])))
    print(g.round(2).sort_values("cost_median", ascending=False))
    sup9 = s[s.supplier_id.eq("SUP_09")]
    others = s[s.supplier_id.ne("SUP_09") & s.sku_id.isin(sup9.sku_id)]
    shared = set(sup9.sku_id) & set(others.sku_id)
    ratio = (sup9[sup9.sku_id.isin(shared)].groupby("sku_id").unit_cost.median()
             / others[others.sku_id.isin(shared)].groupby("sku_id").unit_cost.median())
    print(f"\nSUP_09 vs peers on {len(shared)} shared SKUs — median price ratio: {ratio.median():.2f}x")
    spend = (sup9.quantity * sup9.unit_cost).sum()
    print("SUP_09 spend: Rs %.0fM | excess vs peer pricing: Rs %.0fM" % (spend / 1e6, spend * (1 - 1 / ratio.median()) / 1e6))


def q3(df):
    print("\n=== Q3: stockouts / imbalance ===")
    neg = df[df.stock_after < 0]
    print("negative stock_after events:", len(neg), "| SKUs affected:", neg.sku_id.nunique(), "of", df.sku_id.nunique())
    print("by warehouse:", neg.warehouse_id.value_counts().to_dict())
    sku = df.groupby("sku_id").agg(movements=("movement_id", "size"),
                                   neg_events=("stock_after", lambda s: (s < 0).sum()),
                                   min_stock=("stock_after", "min"))
    print("\nworst SKUs:")
    print(sku.sort_values(["neg_events", "min_stock"], ascending=[False, True]).head(8))
    print("\nrecorded stockouts (stock_before == 0):", (df.stock_before == 0).sum())


def q4(raw, df):
    print("\n=== Q4: data quality ===")
    print("exact duplicate rows:", raw.duplicated().sum())
    print("missing stock_after:", raw.stock_after.isna().sum())
    print("negative stock_after:", (raw.stock_after < 0).sum())
    print("stock-equation violations (checkable rows):", int(df.math_err.sum()), "of", int(df.math_err.notna().sum()))
    print("missing movement_date:", raw.movement_date.isna().sum(), "| expected_date:", raw.expected_date.isna().sum())
    print("supplier_id non-null == Inbound rows:", raw.supplier_id.notna().sum() == (raw.movement_type == "Inbound").sum())
    print("customer_id non-null == Outbound rows:", raw.customer_id.notna().sum() == (raw.movement_type == "Outbound").sum())
    adj = raw[raw.movement_type == "Adjustment"].quantity
    print("Adjustment quantities all positive (unsigned):", (adj > 0).all(), "| min:", adj.min(), "max:", adj.max())


if __name__ == "__main__":
    df = clean(RAW)
    print("rows raw:", len(RAW), "-> clean:", len(df))
    q1(df); q2(df); q3(df); q4(RAW, df)
