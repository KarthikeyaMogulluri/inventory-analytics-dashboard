# Business Answers

Candidate name: Karthikeya Mogulluri
Date: 2026-07-28

All numbers reproducible via `python analysis.py`. Cleaning applied first: dropped 15 exact
duplicate rows (5,015 → 5,000). Structural nulls (supplier only on Inbound, customer only on
Outbound) verified as by-design, not defects. Details in Q4.

---

## Q1. Which warehouse has the highest stock discrepancy rate, and what's actually driving it?

**Answer:**

**WH_06 (Pune) — 11.3% of its movements end in `Discrepancy` status**, vs a company range of
8.2–10.1% (best: WH_03 Delhi at 8.2%; company average 9.4%).

What's driving WH_06:

1. **Transfers and adjustments, not regular flow.** WH_06's discrepancy rate on Transfers is
   **14.2%** (worst of any warehouse × movement-type cell alongside its 13.8% on Adjustments), vs
   ~9.7% company-average for transfers. Inbound/outbound at WH_06 are elevated but closer to peers
   (10.2% / 11.0%).
2. **It's chronic, not episodic.** WH_06 is at or above 10% in five of six months (peaking at
   14.9% in January) — so this is process, not one bad cycle count.
3. A second, independent integrity signal ranks warehouses differently: the rate at which
   `stock_before ± quantity ≠ stock_after` (ledger math errors) is worst at **WH_04 (3.7%)** —
   while WH_04 has the *fewest* status discrepancies and negative-stock events. That combination
   suggests WH_04 under-reports discrepancies rather than lacks them; I'd audit its flagging
   discipline alongside fixing WH_06's transfer process.

**How I checked it (query/method):**
Discrepancy rate = `status == 'Discrepancy'` share, by warehouse, by warehouse × movement type, and
by month; independent check recomputing the stock equation per row (excluding Adjustments, where
`quantity` doesn't map to a signed delta, and rows missing `stock_after`).

---

## Q2. Is there a relationship between unit cost and quantity across suppliers? Which supplier(s) deviate, and by how much?

**Answer:**

**No meaningful cost–quantity relationship exists** — overall correlation −0.02 on supplier
(inbound) movements, and per-supplier correlations sit between −0.05 and +0.23. In plain terms:
there are **no volume discounts** in this purchasing data; order size doesn't move unit price for
any supplier.

The deviation that matters is **price level, and it's SUP_09**: median unit cost **₹9,916 vs
₹877–₹1,179 for the other 11 suppliers** — roughly 10× the market. This isn't a product-mix story:
on the **110 SKUs that SUP_09 shares with other suppliers, SUP_09's median price is 9.64× the
others' price for the *same SKU***. It supplies 147 of 1,487 inbound movements (~10% of volume) at
~10× cost, which implies inbound spend attributable to the premium of roughly **₹300M+ over six
months** (excess ≈ SUP_09 spend × (1 − 1/9.64)).

Every other supplier prices within a tight ±15% band of each other. SUP_09 is either a decimal/
currency defect in the feed or a procurement failure; either way, no analysis of inventory value or
COGS from this table is trustworthy until it's resolved.

**How I checked it (query/method):**
Pearson correlation of unit_cost vs quantity overall and per supplier (inbound rows); median unit
cost per supplier; same-SKU comparison — for each SKU sold by both SUP_09 and others, ratio of
median prices, then the median of those ratios.

---

## Q3. Which SKU(s) show signs of frequent stockouts or inventory imbalance? What would you recommend doing about it?

**Answer:**

**201 movements (4%) end with negative stock — an impossible state — touching 146 of 300 SKUs.**
The worst offenders: **SKU_0172 (4 negative-stock events, bottoming at −258 units), SKU_0033,
SKU_0070 (−394, the deepest), SKU_0020, SKU_0024, SKU_0265 and SKU_0056** (3 events each). Since
physical stock can't be negative, each event means the system believed there was more inventory
than existed — i.e. these SKUs are being **oversold from phantom stock**, which is a stockout the
customer feels but the system never records. Consistent with that, classic recorded stockouts
(`stock_before == 0`) appear exactly once in 5,000 movements — the system almost never *admits*
being out of stock while going negative 201 times.

Negative events are spread across five warehouses (34–43 each) but **WH_04 has only 5**, again
suggesting WH_04's ledger behaves differently (see Q1).

Recommendations, in order:
1. **Block negative-stock transactions in the WMS** — force an exception workflow instead of
   silently going below zero. This converts invisible errors into countable ones.
2. **Cycle-count the ~15 repeat-offender SKUs first** (weekly until clean), since repeat negatives
   indicate a standing book-vs-physical gap, not one-off timing.
3. **Re-derive stock from the movement ledger per SKU × warehouse** and reconcile against
   `stock_before/after` snapshots — the 76 rows where the maths doesn't add up (Q4) show the
   snapshots themselves drift.
4. Revisit reorder points only *after* the record is trusted; tuning replenishment on phantom
   inventory automates the wrong answer.

**How I checked it (query/method):**
Counted `stock_after < 0` events and minimum stock per SKU; distribution across warehouses;
`stock_before == 0` frequency as the "recorded stockout" baseline; cross-referenced with the
stock-equation mismatch check.

---

## Q4. What data quality issues did you find, and how did you handle them?

**Answer:**

1. **15 exact duplicate rows** (duplicate movement_ids, identical values). Dropped → 5,000 rows.
2. **916 missing `stock_after` (18%)** — excluded from stock-level analyses; noted that any
   "current stock" report built from last-known `stock_after` is stale for those chains.
3. **201 negative `stock_after` values** — kept, deliberately: they're impossible as facts but
   they're the core *signal* for Q3. Treated as integrity failures, not measurements.
4. **76 rows (1.7%) violate the stock equation** (`stock_before ± quantity ≠ stock_after`) on
   non-adjustment movements — the ledger and snapshots disagree even ignoring negatives.
5. **74 missing movement_date / 75 missing expected_date** — excluded from monthly trends.
6. **Structural nulls verified, not "fixed"**: supplier_id is null on exactly all non-Inbound rows
   (1,487 non-null = inbound count) and customer_id non-null exactly on Outbound (1,766). By
   design; imputing or dropping these would have been wrong.
7. **SUP_09's 10× pricing** (Q2) — flagged for source verification rather than corrected; dividing
   by 10 on a hunch would manufacture data.
8. **`Adjustment` movements carry unsigned quantities** (min +1, max +500, no negatives), so the
   direction of an adjustment is unrecoverable — excluded from the stock-equation check and flagged:
   as recorded, adjustments can't be audited.

**How I checked it (query/method):** null counts per column and per movement type; full-row and ID
duplicate checks; per-row recomputation of the stock equation with movement-type signs; range checks
on quantity, cost and stock columns; date parsing with coercion.

---

## Q5. If you could track exactly one metric weekly to catch inventory problems early, what would it be and why?

**Answer:**

**Weekly ledger-integrity failure rate per warehouse** — the share of that week's movements that
either violate the stock equation or produce negative stock, shown as one small bar per warehouse.

Why this over the obvious candidate (discrepancy rate):

- **It's computed from the data, not from human flagging.** The `Discrepancy` status depends on
  staff choosing to flag — and the WH_04 pattern (lowest flagged discrepancies, highest math-error
  rate, suspiciously few negative-stock events) shows flagging discipline varies by site. A derived
  metric can't be gamed or under-reported.
- **It catches every failure mode found in this dataset with one number**: phantom-stock overselling
  (negative stock), snapshot drift (equation violations), and it would surface a WH_06-style chronic
  problem within a week or two instead of after a quarter of bad counts.
- **It's leading**: ledger corruption precedes the expensive symptoms — stockouts, write-offs,
  failed audits — usually by weeks.

Paired action threshold: any warehouse over ~2% for two consecutive weeks triggers a targeted cycle
count of the SKUs behind the failures.

---

## Anything else you'd flag if this were a real dataset at FreightFox?

- **SUP_09 is a same-day escalation** — at face value it's ~₹300M of overpayment in six months; if
  it's a decimal-shift defect instead, every inventory-valuation and COGS number downstream of this
  feed is inflated too. Either possibility is urgent.
- **Unsigned adjustments are an audit hole**: an adjustment column that can't express shrinkage vs
  correction direction makes shrinkage analysis impossible and is a classic place for losses to
  hide.
- **WH_04 warrants a quiet process audit**: best-looking on flagged discrepancies, worst on
  arithmetic integrity — the profile of a site that fixes numbers rather than reports problems.
- The 18% missing `stock_after` suggests the snapshot write sometimes fails silently; fix the
  pipeline before building any "live stock" product on this table.
