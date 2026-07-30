# Warehouse Inventory Analytics — Take-Home

Analysis of ~5,000 warehouse movements across 6 sites: discrepancy drivers, supplier cost
anomalies, phantom-stock detection, and data quality. Written answers in
[BUSINESS_ANSWERS.md](BUSINESS_ANSWERS.md).

**Live dashboard:** https://ngxz7wddxykcdz47xv9xx7.streamlit.app

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py        # dashboard at http://localhost:8501
python analysis.py          # prints every number cited in BUSINESS_ANSWERS.md
```

## Approach

1. **Profile first**: nulls, duplicates, range checks — and verify which nulls are structural
   (supplier only on Inbound, customer only on Outbound) before "fixing" anything.
2. **Derive integrity metrics instead of trusting flags.** Beyond the human-flagged `Discrepancy`
   status, I recomputed the stock equation (`stock_before ± quantity = stock_after`) per row. The
   two measures disagree in a telling way: WH_04 flags the fewest discrepancies but fails the
   arithmetic most — a site that likely under-reports rather than under-errs.
3. **Compare like with like**: supplier prices benchmarked on shared SKUs (same SKU, different
   supplier), which is what turns "SUP_09 is expensive" into "SUP_09 charges 9.64× for identical
   items".
4. **Dashboard mirrors the answers**: one tab per business question, finding stated on the chart.

Key findings: WH_06 Pune has a chronic transfer/adjustment accuracy problem; SUP_09 prices at ~10×
peers on identical SKUs (₹300M+ exposure or a decimal-shift defect); the system oversold phantom
inventory 201 times while recording a stockout exactly once.

## Stack

Python · pandas · Streamlit · Plotly. Built with AI assistance (Claude Code) for speed;
every number verified by the reproducible `analysis.py` script.

## Deploy

Push this repo to GitHub → [share.streamlit.io](https://share.streamlit.io) → New app →
point at `app.py`. No secrets or config needed.
