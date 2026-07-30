import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Warehouse Inventory Dashboard", page_icon="📦", layout="wide")

SIGN = {"Inbound": 1, "Return": 1, "Outbound": -1, "Transfer": -1}


@st.cache_data
def load():
    df = pd.read_csv("data/inventory_movements.csv").drop_duplicates()
    df["disc"] = df.status.eq("Discrepancy")
    df["month"] = pd.to_datetime(df.movement_date, errors="coerce").dt.to_period("M").astype(str)
    sign = df.movement_type.map(SIGN)
    checkable = sign.notna() & df.stock_after.notna()
    df["math_err"] = np.where(checkable, (df.stock_before + sign * df.quantity - df.stock_after).abs() > 0.01, np.nan)
    return df


df = load()

st.title("📦 Warehouse Inventory — Accuracy & Cost Anomalies")
st.caption("5,000 movements across 6 warehouses, Jan–Jun 2026 · 15 duplicate rows removed · "
           "full reasoning in BUSINESS_ANSWERS.md")

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Movements", f"{len(df):,}")
c2.metric("Discrepancy rate", f"{df.disc.mean():.1%}")
c3.metric("Negative-stock events", f"{(df.stock_after < 0).sum()}")
c4.metric("Ledger math errors", f"{int(df.math_err.sum())}")
c5.metric("Missing stock_after", f"{df.stock_after.isna().mean():.0%}")

tab1, tab2, tab3, tab4 = st.tabs(
    ["Q1 · Warehouses", "Q2 · Supplier pricing", "Q3 · SKU health", "Q4 · Data quality"])

with tab1:
    st.subheader("WH_06 Pune worst on flagged discrepancies (11.3%) — driven by transfers & adjustments")
    left, right = st.columns(2)
    g = (df.groupby(["warehouse_id", "warehouse_city"]).disc.mean().mul(100).round(1)
         .reset_index().sort_values("disc", ascending=False))
    g["label"] = g.warehouse_id + " " + g.warehouse_city
    fig = px.bar(g, x="label", y="disc", text="disc", labels={"disc": "discrepancy %", "label": ""})
    fig.add_hline(y=df.disc.mean() * 100, line_dash="dash", annotation_text="company avg")
    left.plotly_chart(fig, width="stretch")
    piv = (df.pivot_table(index="warehouse_id", columns="movement_type", values="disc", aggfunc="mean") * 100).round(1)
    right.plotly_chart(px.imshow(piv, text_auto=True, color_continuous_scale="Reds",
                                 labels={"color": "disc %"}), width="stretch")
    both = pd.DataFrame({
        "flagged discrepancy %": df.groupby("warehouse_id").disc.mean() * 100,
        "ledger math-error %": df.groupby("warehouse_id").math_err.mean() * 100}).round(1).reset_index()
    st.plotly_chart(px.bar(both.melt(id_vars="warehouse_id"), x="warehouse_id", y="value",
                           color="variable", barmode="group", labels={"value": "%", "variable": ""},
                           title="Flagged vs derived errors: WH_04 flags least but fails the stock equation most"),
                    width="stretch")

with tab2:
    st.subheader("No volume discounts anywhere — but SUP_09 charges ~10× for the same SKUs")
    left, right = st.columns(2)
    s = df[df.supplier_id.notna()]
    fig = px.scatter(s, x="quantity", y="unit_cost", log_y=True,
                     color=np.where(s.supplier_id.eq("SUP_09"), "SUP_09", "other suppliers"),
                     labels={"unit_cost": "unit cost (₹, log)", "color": ""})
    left.plotly_chart(fig, width="stretch")
    g = s.groupby("supplier_id").unit_cost.median().sort_values(ascending=False).round(0).reset_index()
    right.plotly_chart(px.bar(g, x="supplier_id", y="unit_cost", text="unit_cost",
                              labels={"unit_cost": "median unit cost (₹)"}), width="stretch")
    st.warning("Cost–quantity correlation is ~0 for every supplier (−0.05 to +0.23). SUP_09: median "
               "₹9,916 vs ₹877–1,179 peers; 9.64× on the 110 SKUs it shares with other suppliers "
               "≈ ₹300M+ excess spend — or a decimal-shift data defect. Escalate either way.")

with tab3:
    st.subheader("Phantom stock: 201 movements end below zero across 146 SKUs")
    left, right = st.columns(2)
    sku = df.groupby("sku_id").agg(neg_events=("stock_after", lambda s: (s < 0).sum()),
                                   min_stock=("stock_after", "min")).reset_index()
    worst = sku.sort_values(["neg_events", "min_stock"], ascending=[False, True]).head(10)
    left.plotly_chart(px.bar(worst, x="sku_id", y="neg_events", hover_data=["min_stock"],
                             labels={"neg_events": "negative-stock events"}), width="stretch")
    neg = df[df.stock_after < 0].warehouse_id.value_counts().reset_index()
    right.plotly_chart(px.bar(neg, x="warehouse_id", y="count",
                              labels={"count": "negative-stock events"}), width="stretch")
    st.info("Recorded stockouts (stock_before = 0) appear once in 5,000 movements while stock goes "
            "negative 201 times — the system oversells phantom inventory instead of admitting "
            "stockouts. Fix: block negative transactions in the WMS, then cycle-count repeat "
            "offenders (SKU_0172, SKU_0070, SKU_0033, …).")

with tab4:
    st.subheader("Issues found before trusting anything")
    st.markdown("""
| Issue | Size | Handling |
|---|---|---|
| Exact duplicate rows | 15 | dropped |
| Missing `stock_after` | 916 (18%) | excluded from stock analyses |
| Negative `stock_after` | 201 | kept as the Q3 signal, not as fact |
| Stock-equation violations | 76 (1.7% of checkable) | independent integrity metric |
| Missing movement / expected dates | 74 / 75 | excluded from trends |
| supplier/customer nulls | structural (by movement type) | verified by-design, untouched |
| `Adjustment` quantities unsigned | all 477 | direction unrecoverable — flagged |
""")
    trend = (df.dropna(subset=["month"]).groupby(["month", "warehouse_id"])
             .agg(integ=("math_err", "mean")).mul(100).reset_index())
    st.plotly_chart(px.line(trend, x="month", y="integ", color="warehouse_id", markers=True,
                            labels={"integ": "ledger-integrity failure %"},
                            title="The one weekly metric: derived ledger-integrity failures per warehouse (shown monthly)"),
                    width="stretch")
