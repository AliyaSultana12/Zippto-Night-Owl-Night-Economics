
# Zippto Night Owl — Night Economics
## Data Analyst (Gen AI) Project Report

| Project Detail | Information |
|---|---|
| Project | Zippto Night Owl |
| Role | Data Analyst (Gen AI) |
| Analysis Period | 3 August – 22 November 2026 |
| Launch Date | 28 September 2026 |
| Night Definition | 00:00–04:00 IST |
| Cities | Bengaluru, Mumbai, Gurugram, Hyderabad |
---

# 1. Executive Summary

Zippto introduced midnight-to-4 AM grocery delivery across four cities and waived delivery fees for a randomly assigned half of users.

The objective of this project is to determine whether night-time grocery deliveries generate profitable growth or result in operating losses.

The analysis covers approximately 340,000 raw order rows across 16 weeks.

### Key Findings

| Metric | Result |
|---|---:|
| Raw order rows | 340,249 |
| Cleaned delivered orders | 316,981 |
| Delivered orders since launch | 173,726 |
| Night order share | 16.89% |
| Night repeat rate | 85.72% |
| Night contribution/order | -₹24.36 |
| Day contribution/order | +₹94.88 |
| Worst night city | Hyderabad |
| Hyderabad night CM/order | -₹54.67 |
| Free-delivery frequency lift | +14.85% |

### Executive Conclusion

Night-time orders are loss-making after accounting for rider, packaging and night-store operating costs.

Free delivery increases night-order frequency but does not significantly improve conversion or average order value. It also reduces contribution margin per assigned user.

**Recommendation:** Do not expand blanket free night delivery. Introduce targeted incentives and city-level operating cost controls.

---

# 2. Dataset Description

The supplied dataset contains:

- Orders
- Customers
- Stores
- Riders
- Experiment assignments
- Rider cost by hour
- Night-store and packaging costs

### Dataset files

| File | Purpose |
|---|---|
| orders.csv | Order transactions |
| customers.csv | Customer information |
| stores.csv | Store information |
| riders.csv | Rider information |
| experiment_assignment.csv | Experiment group assignment |
| cost_rider_by_hour.csv | Rider cost by hour |
| cost_sheet.json | Operating cost assumptions |
| questions.md | Business questions |

The analysis uses cleaned and delivered orders for the business metrics.

---

# 3. Data Quality and Cleaning (M1)

The original dataset contains 340,249 raw order rows.

Several data-quality problems were identified and handled.

### 3.1 Data Quality Audit

| Issue | Raw Count | After Cleaning |
|---|---:|---:|
| Raw order rows | 340,249 | 340,249 |
| Duplicate order rows removed | 3,702 | 336,547 |
| City spellings normalized | 102,359 | 4 canonical cities |
| UTC-stamped timestamps | 102,224 | 0 unconverted |
| Test rows removed | 917 | 0 |
| Refund rows | 10,128 | 10,005 |
| Cancelled rows | 8,793 | 8,661 |
| Delivered rows | 321,328 | 316,981 |

**Important:** The UTC count of 102,224 is the raw count before deduplication. There were 100,367 UTC-stamped rows after deduplication.

### 3.2 Duplicate Orders

Duplicate records were identified using `order_id`.

The dataset contained 3,702 additional rows with duplicate order IDs.

The preferred representation was retained when duplicate records were encountered.

Only 1,133 duplicate extras were byte-identical. Therefore, exact-row deduplication alone would have missed many duplicate orders.

### 3.3 City Standardization

The following inconsistent names and variations were standardized:

- Bangalore, Bengaluru and BLR → Bengaluru
- Bombay and Mumbai → Mumbai
- Gurgaon and Gurugram → Gurugram
- Hyd and Hyderabad → Hyderabad

Whitespace and case variations were also handled.

### 3.4 Timestamp Conversion

The dataset contains two timestamp formats:

- UTC timestamps ending in `Z`
- Naive timestamps from the app, treated as IST

All UTC timestamps were converted to Asia/Kolkata before calculating the order hour.

This is important because an order recorded in UTC could fall into a different local hour after conversion.

### 3.5 Refund Handling

Refund records were retained separately as negative refund events.

Refunds were linked to their original orders by removing the `-R` suffix from refund order IDs.

Refund GMV was deducted when calculating net GMV and net revenue.

### 3.6 Test and Cancelled Orders

Orders with `is_test=True` were excluded.

Cancelled orders were excluded from the delivered-order analysis.

### 3.7 Final Dataset

After deduplication, test-order exclusion and status filtering:

**Final cleaned delivered orders = 316,981**

---

# 4. Unit Economics (M2)

The objective is to calculate the contribution margin of night and day orders.

### 4.1 Revenue Calculation

Net Revenue:

`Gross Margin × (GMV - Discount - Refund GMV) + Delivery Fee`

The gross-margin percentage used is 22%, based on the cost-sheet interpretation.

### 4.2 Variable Costs

Variable costs include:

- Rider cost according to the order hour.
- Packaging cost per order.

### 4.3 Fixed Night Store Costs

Night store costs are calculated using:

`Enabled Stores × Operating Nights × Cost Per Store Per Night`

The analysis includes all enabled store-nights, including nights with zero orders.

The total city-level night store cost is allocated across that city's night orders.

### 4.4 Contribution Margin

`Contribution Margin = Net Revenue - Rider Cost - Packaging Cost - Night Store Cost`

### 4.5 Night Versus Day Results

| Metric | Night | Day |
|---|---:|---:|
| Average Order Value | ₹475.08 | ₹575.30 |
| On-Time Delivery | 80.31% | 66.58% |
| Refund Rate | 2.72% | 1.81% |
| Contribution Margin/Order | -₹24.36 | +₹94.88 |

### Interpretation

Night orders have negative contribution margin after full night-store overhead.

Day orders generate positive contribution margin.

Night operations therefore require changes in pricing, order volume, capacity allocation or store operating costs.

### 4.6 City-Level Night Profitability

The weakest-performing city is:

**Hyderabad: -₹54.67 contribution margin per night order.**

City and hour-level contribution calculations are available in:

`outputs/hourly_city_margin.csv`

`outputs/night_city_margin.csv`

---

# 5. Answers to the 12 Business Questions (M3)

## Question 1: How many delivered orders are there after cleaning across all 16 weeks?

**Answer: 316,981 delivered orders.**

Query logic:

```sql
SELECT COUNT(*)
FROM cleaned_orders
WHERE status = 'DELIVERED'
  AND is_test = FALSE;
```

The dataset was deduplicated using order_id before counting.

---


## Question 2: What is the net GMV by city since launch?

Net GMV = Gross GMV - Refund GMV.

| Rank | City | Net GMV |
|---:|---|---:|
| 1 | Bengaluru | ₹32,123,771.74 |
| 2 | Mumbai | ₹29,164,027.49 |
| 3 | Gurugram | ₹17,017,372.66 |
| 4 | Hyderabad | ₹16,815,852.52 |

```sql
SELECT
    city_clean,
    SUM(gmv - refund_gmv) AS net_gmv
FROM delivered_orders
WHERE created_ist >= TIMESTAMP '2026-09-28 00:00:00'
GROUP BY city_clean
ORDER BY net_gmv DESC;
```


## Question 3: What percentage of orders since launch are night orders?

**Answer: 16.89%**

Night orders: 29,343

Total delivered orders since launch: 173,726

```sql
SELECT
    100.0 *
    SUM(CASE WHEN EXTRACT(HOUR FROM created_ist) < 4
        THEN 1 ELSE 0 END)
    / COUNT(*) AS night_order_share
FROM delivered_orders
WHERE created_ist >= TIMESTAMP '2026-09-28 00:00:00';
```

---

## Question 4: What is the average order value of night and day orders?

| Order Type | AOV |
|---|---:|
| Night | ₹475.08 |
| Day | ₹575.30 |

```sql
SELECT
    CASE
        WHEN EXTRACT(HOUR FROM created_ist) < 4
        THEN 'Night'
        ELSE 'Day'
    END AS order_type,
    AVG(gmv) AS average_order_value
FROM delivered_orders
WHERE created_ist >= TIMESTAMP '2026-09-28 00:00:00'
GROUP BY order_type;
```

---

## Question 5: What percentage of orders are delivered on time?

| Order Type | On-Time Percentage |
|---|---:|
| Night | 80.31% |
| Day | 66.58% |

An order is considered on time when delivered minutes are less than or equal to promised minutes.

```sql
SELECT
    CASE
        WHEN EXTRACT(HOUR FROM created_ist) < 4
        THEN 'Night'
        ELSE 'Day'
    END AS order_type,
    100.0 *
    SUM(CASE
        WHEN delivered_minutes <= promised_minutes
        THEN 1 ELSE 0 END)
    / COUNT(*) AS on_time_percentage
FROM delivered_orders
WHERE created_ist >= TIMESTAMP '2026-09-28 00:00:00'
GROUP BY order_type;
```

---

## Question 6: What is the contribution margin per order for night and day orders?

| Order Type | Contribution Margin |
|---|---:|
| Night | -₹24.36 |
| Day | +₹94.88 |

The calculation subtracts rider costs, packaging costs and allocated night-store costs from net revenue.

```sql
SELECT
    band,
    SUM(net_revenue
        - rider_cost
        - packaging_cost
        - fixed_store_cost_alloc) / COUNT(*)
        AS contribution_margin_per_order
FROM delivered_economics
GROUP BY band;
```

---

## Question 7: Which city has the most negative contribution margin per night order?

**Answer: Hyderabad**

Contribution margin: **-₹54.67 per night order.**

```sql
SELECT
    city_clean,
    SUM(contribution_margin)
        / COUNT(*) AS cm_per_night_order
FROM delivered_economics
WHERE band = 'Night'
GROUP BY city_clean
ORDER BY cm_per_night_order ASC
LIMIT 1;
```

---

## Question 8: What is the night repeat rate?

**Answer: 85.72%**

7,687 of 8,968 customers with at least one night order placed two or more night orders.

```sql
SELECT
    100.0 *
    COUNT(CASE WHEN night_orders >= 2 THEN 1 END)
    / COUNT(*) AS night_repeat_rate
FROM (
    SELECT customer_id,
           COUNT(*) AS night_orders
    FROM delivered_orders
    WHERE created_ist >= TIMESTAMP '2026-09-28 00:00:00'
      AND EXTRACT(HOUR FROM created_ist) < 4
    GROUP BY customer_id
) customer_orders;
```

---

## Question 9: What is the refund rate for night and day orders?

| Order Type | Refund Rate |
|---|---:|
| Night | 2.72% |
| Day | 1.81% |

Formula:

`Refund Rate = Refunded GMV / Gross GMV × 100`

```sql
SELECT
    band,
    100.0 * SUM(refund_gmv) / SUM(gmv)
        AS refund_rate
FROM delivered_with_refunds
GROUP BY band;
```

---

## Question 10: How many duplicate order rows were removed?

**Answer: 3,702 rows.**

```sql
SELECT
    COUNT(*) - COUNT(DISTINCT order_id)
        AS duplicate_rows_removed
FROM raw_orders;
```

Duplicates were identified using order_id.

---

## Question 11: How many raw rows contain UTC timestamps?

**Answer: 102,224 rows.**

This is the raw count before deduplication.

```sql
SELECT COUNT(*)
FROM raw_orders
WHERE created_at LIKE '%Z';
```

These timestamps were converted from UTC to IST before applying the night-order definition.

---

## Question 12: What is the free-delivery experiment effect on night orders per assigned user?

| Experiment Group | Night Orders per Assigned User |
|---|---:|
| Control | 0.6501 |
| Free Delivery | 0.7467 |

**Frequency lift: +14.85%**

Formula:

`Lift = (Treatment Frequency / Control Frequency - 1) × 100`

```sql
SELECT
    experiment_group,
    COUNT(DISTINCT customer_id) AS assigned_users,
    SUM(night_orders) * 1.0
        / COUNT(DISTINCT customer_id)
        AS night_orders_per_assigned_user
FROM experiment_user_level
GROUP BY experiment_group;
```

The denominator includes all assigned users, including users who placed zero night orders.

---

# 6. Experiment Analysis (M4)

The experiment compares customers assigned to:

- Control: regular delivery fee.
- Treatment: free delivery.

### 6.1 Experiment Assignment

| Group | Assigned Users |
|---|---:|
| Control | 20,902 |
| Free Delivery | 21,098 |

All assigned users are included in the user-level frequency and conversion analysis, including zero-order users.

### 6.2 Conversion Results

| Metric | Control | Free Delivery |
|---|---:|---:|
| Night Conversion | 21.18% | 21.53% |
| All-Order Conversion | 89.46% | 89.50% |

Night conversion treatment-control difference:

+0.35 percentage points.

P-value: 0.3773.

Any-order conversion treatment-control difference:

Approximately +0.04 percentage points.

P-value: 0.8909.

Neither conversion result is statistically significant at the 5% level.

### 6.3 Night Order Frequency

| Metric | Control | Free Delivery |
|---|---:|---:|
| Night Orders/User | 0.6501 | 0.7467 |

Difference: +0.0966 orders per assigned user.

95% Confidence Interval: [0.0670, 0.1262]

P-value: <0.001.

This indicates a statistically significant increase in night-order frequency.

### 6.4 Night GMV per Assigned User

| Metric | Control | Free Delivery |
|---|---:|---:|
| Night GMV/User | ₹308.51 | ₹355.09 |

Difference: +₹46.57.

95% Confidence Interval: [₹32.03, ₹61.11]

P-value: <0.001.

### 6.5 Contribution Margin per Assigned User

| Metric | Control | Free Delivery |
|---|---:|---:|
| Night Contribution/User | -₹10.73 | -₹23.26 |

Difference: -₹12.53.

95% Confidence Interval: [-₹14.17, -₹10.89]

P-value: <0.001.

The free-delivery group has significantly lower contribution margin per assigned user.

### 6.6 Average Order Value Comparison

This is a purchaser-only comparison among users who placed at least one night order.

| Metric | Control | Free Delivery |
|---|---:|---:|
| Average Order Value | ₹474.34 | ₹473.89 |

Difference: -₹0.45.

95% Confidence Interval: [-₹6.45, ₹5.56]

P-value: 0.8845.

There is no statistically significant evidence that free delivery increases AOV.

This is not an intent-to-treat comparison because it conditions on customers who purchased.

### 6.7 Novelty Effect

Weekly night-order frequency lift:

| Week Starting | Frequency Lift |
|---|---:|
| 28 September 2026 | 36.57% |
| 5 October 2026 | 27.19% |
| 12 October 2026 | 12.05% |
| 19 October 2026 | 14.42% |
| 26 October 2026 | 10.19% |
| 2 November 2026 | 12.51% |
| 9 November 2026 | 7.47% |
| 16 November 2026 | -0.03% |

The free-delivery advantage declines over the eight-week experiment.

This suggests that the early promotional effect is not sustained.


### 6.8 Randomisation Checks

The experiment included 20,902 control users and 21,098 free-delivery users.

**City distribution**

| City | Control | Free Delivery |
|---|---:|---:|
| Bengaluru | 7,119 | 7,255 |
| Gurugram | 3,798 | 3,729 |
| Hyderabad | 3,731 | 3,727 |
| Mumbai | 6,254 | 6,387 |

Chi-square statistic: 2.4062  
Degrees of freedom: 3  
P-value: 0.4925

There is no statistically significant evidence of a difference in city distribution.

**Pre-launch customer activity**

| Metric | Control | Free Delivery | P-value |
|---|---:|---:|---:|
| Orders per user | 3.4141 | 3.4076 | 0.8257 |
| Gross GMV per user | ₹1,972.91 | ₹1,961.78 | 0.5337 |

Both pre-launch comparisons show no statistically significant difference.

**Signup-age comparison**

Control average signup age: 256.57 days  
Free-delivery average signup age: 253.62 days  
Difference: -2.95 days  
95% CI: [-5.16, -0.74]  
P-value: 0.00885  
Standardized mean difference: -0.0255

Although statistically significant, the standardized difference is small. It should be recorded as a minor baseline imbalance and considered in a sensitivity analysis.

**Overall interpretation**

The two groups are broadly comparable in city distribution and historical purchasing activity. The observed signup-age difference is small, but it is an important caveat when interpreting the experiment.
 

# 7. Interactive Dashboard (M5)

The dashboard was developed using Streamlit.

### Dashboard Features

**Business KPIs**
- Delivered orders
- GMV
- Average order value
- Contribution margin per order
- Night repeat rate
- On-time delivery

**Filters**
- City
- Hour band
- Week
- Experiment group

**Analysis Sections**
- Night versus day performance
- Orders by hour
- Contribution margin by hour
- City-wise economics
- Experiment summary
- Statistical significance
- Confidence intervals
- AOV comparison
- Weekly experiment results
- Data-quality audit
- Order-level drill-down
- CSV export

### Run the Dashboard

```bash
pip install -r requirements.txt
streamlit run app.py
```

---

# 8. CFO Decision Memo (M6)

## Decision: Do Not Expand Blanket Free Night Delivery

### Evidence 1 — Negative Night Contribution Margin

Night orders generate -₹24.36 contribution per order after rider, packaging and night-store costs.

Day orders generate +₹94.88 contribution per order.

This indicates that night operations are currently less profitable.

### Evidence 2 — Free Delivery Increases Frequency but Not Conversion or AOV

Free delivery increases night-order frequency by 14.85%.

However:

- Night conversion does not improve significantly.
- Overall conversion does not improve significantly.
- AOV does not improve significantly.

The promotion generates more order frequency without demonstrating profitable growth.

### Evidence 3 — Contribution Margin Declines

Free-delivery customers generate -₹23.26 night contribution per assigned user compared with -₹10.73 in the control group.

The treatment-control difference is -₹12.53, with a 95% confidence interval of approximately -₹14.17 to -₹10.89.

The early frequency lift also fades by week eight.

### Recommended Actions

1. Stop blanket free night delivery.
2. Test minimum basket values.
3. Introduce targeted delivery incentives.
4. Review rider utilization and store-night operating costs.
5. Evaluate profitability separately for each city.
6. Continue only where fully loaded contribution economics justify it.

### Risks

- Only eight post-launch weeks are available.
- The observed novelty effect may change over longer periods.
- Cancelled orders are excluded from the delivered-order economics.
- Fixed-cost allocation assumptions can influence contribution margin.
- Experiment conclusions depend on successful randomisation and correct treatment assignment.

---

# 9. AI Judgment (M7)

### Where AI Helped

AI assisted with:

- Identifying possible data-quality issues.
- Structuring analytical workflows.
- Drafting SQL query logic.
- Organizing dashboard components.
- Preparing report sections and business recommendations.

### How AI Results Were Checked

All major analytical figures were recalculated from the supplied dataset using Python and Pandas.

The checks included:

- Duplicate order ID counts.
- UTC timestamp counts before and after deduplication.
- City standardization.
- Test and cancelled order exclusions.
- Refund linking.
- Contribution margin calculations.
- Experiment group comparisons.

### One Place Where AI Was Wrong

An initial approach considered only exact duplicate rows.

That approach would have missed duplicate order IDs with different timestamp representations or city formatting.

The final deduplication method uses order_id instead of full-row equality.

The raw UTC timestamp count was also independently checked against the original archive and confirmed as 102,224, rather than the post-deduplication count of 100,367.

---

# 10. Project Limitations

1. The experiment covers only eight post-launch weeks.
2. The long-term customer habit effect is not established.
3. Store fixed-cost allocation is an explicit analytical assumption.
4. Cancelled orders are excluded from delivered-order metrics.
5. AOV comparison among purchasers is subject to selection bias.
6. Randomisation balance must be documented before treating the experiment readout as fully validated.

---

# 11. Reproducibility

### Project Files

| File | Purpose |
|---|---|
| app.py | Interactive Streamlit dashboard |
| analysis.py | Python analysis |
| REPORT.md | Complete project report |
| REPORT.pdf | Report for submission |
| CFO_memo.md | One-page CFO recommendation |
| AI_judgment.md | AI-use reflection |
| README.md | GitHub project documentation |
| sql/answer_queries.sql | SQL reference queries |
| outputs/12_answers.csv | Twelve business answers |
| outputs/data_quality_audit.csv | Data-quality audit |
| outputs/experiment_tests.csv | Experiment significance results |
| outputs/experiment_summary.csv | Experiment group summary |
| outputs/experiment_weekly.csv | Weekly experiment results |

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Run Analysis

```bash
python analysis.py --zip data/zippto_night_owl_v1.1.zip
```

### Run Dashboard

```bash
streamlit run app.py
```

---

# 12. Final Conclusion

The analysis indicates that Zippto's night-time grocery delivery operations are currently loss-making after accounting for the full night-store cost allocation.

Free delivery increases night-order frequency but does not significantly improve conversion or AOV. It also reduces contribution margin per assigned user.

The business should prioritize profitability rather than order volume alone.

A targeted incentive strategy, better cost management and city-level operating decisions are recommended before expanding night-time operations.

---

# 13. SQL Validation and Reconciliation

All analytical SQL queries were executed using DuckDB against the original supplied dataset.

The SQL outputs were compared against the independent Python analysis.

### Validation Results

| Validation | Python | SQL | Result |
|---|---:|---:|---|
| Cleaned delivered orders | 316,981 | 316,981 | Match |
| Duplicate rows removed | 3,702 | 3,702 | Match |
| Raw UTC timestamps | 102,224 | 102,224 | Match |
| Night order share | 16.89% | 16.89% | Match |
| Night CM/order | -₹24.36 | -₹24.36 | Match |
| Day CM/order | ₹94.88 | ₹94.88 | Match |
| Night repeat rate | 85.72% | 85.72% | Match |

The four-city net GMV ranking was also reconciled between Python and SQL.

### Experiment Validation

The SQL experiment analysis confirmed:

- Control users: 20,902
- Free-delivery users: 21,098
- Control night orders per assigned user: 0.6501
- Free-delivery night orders per assigned user: 0.7467
- Night-order frequency lift: approximately 14.85%

Statistical significance and confidence intervals were calculated separately using Python's SciPy library.

### Randomisation Diagnostics

- City distribution chi-square p-value: 0.4925.
- Pre-launch order frequency p-value: 0.8257.
- Pre-launch GMV p-value: 0.5337.
- Signup-age p-value: 0.00885.

The signup-age difference was small in standardized terms and was recorded as a baseline caveat.

The agreement between Python and SQL provides an additional check on the analysis calculations.


**Project Name:** Zippto Night Owl — Night Economics  
**Project Category:** Data Analytics | Generative AI | Business Intelligence  
**Tools Used:** Python | Pandas | NumPy | SciPy | SQL | Streamlit  
**Final Business Recommendation:** Optimize night-time operations before scaling free delivery.
