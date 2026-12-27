
from pathlib import Path
import zipfile
import pandas as pd
import numpy as np
from scipy import stats

ROOT = Path(__file__).parent
ZIP_PATH = ROOT / "data" / "zippto_night_owl_v1.1.zip"
OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)

LAUNCH = pd.Timestamp("2026-09-28 00:00:00")

CITY_MAP = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad"
}

def clean_city(series):
    return (
        series.astype(str)
        .str.strip()
        .str.lower()
        .map(CITY_MAP)
    )

def is_true(series):
    return series.astype(str).str.lower().isin(
        ["true", "1", "yes"]
    )

def welch_comparison(treatment, control):

    a = np.asarray(treatment, dtype=float)
    b = np.asarray(control, dtype=float)

    a = a[np.isfinite(a)]
    b = b[np.isfinite(b)]

    difference = a.mean() - b.mean()

    va = a.var(ddof=1)
    vb = b.var(ddof=1)

    se2 = va / len(a) + vb / len(b)
    se = np.sqrt(se2)

    df = se2**2 / (
        (va / len(a))**2 / (len(a) - 1)
        + (vb / len(b))**2 / (len(b) - 1)
    )

    critical = stats.t.ppf(0.975, df)

    p_value = stats.ttest_ind(
        a, b, equal_var=False
    ).pvalue

    pooled_sd = np.sqrt((va + vb) / 2)

    smd = (
        difference / pooled_sd
        if pooled_sd > 0 else 0
    )

    return {
        "control_mean": b.mean(),
        "treatment_mean": a.mean(),
        "difference": difference,
        "ci95_lower": difference - critical * se,
        "ci95_upper": difference + critical * se,
        "p_value": p_value,
        "standardized_mean_difference": smd,
        "control_users": len(b),
        "treatment_users": len(a)
    }


# ------------------------------------------------
# 1. READ ORIGINAL DATASET
# ------------------------------------------------

if not ZIP_PATH.exists():
    raise FileNotFoundError(
        f"Dataset ZIP not found: {ZIP_PATH}"
    )

with zipfile.ZipFile(ZIP_PATH) as z:

    orders = pd.read_csv(z.open("orders.csv"))
    customers = pd.read_csv(z.open("customers.csv"))
    assignment = pd.read_csv(
        z.open("experiment_assignment.csv")
    )

print("\n========== RAW DATA ==========")

print("Raw rows:", len(orders))

utc_mask = (
    orders["created_at"]
    .astype(str)
    .str.endswith("Z")
)

print("Raw UTC timestamps:", int(utc_mask.sum()))


# ------------------------------------------------
# 2. CONVERT TIMESTAMPS TO IST
# ------------------------------------------------

orders["is_utc_raw"] = utc_mask

orders["created_ist"] = pd.NaT

orders.loc[utc_mask, "created_ist"] = (
    pd.to_datetime(
        orders.loc[utc_mask, "created_at"],
        utc=True
    )
    .dt.tz_convert("Asia/Kolkata")
    .dt.tz_localize(None)
    .to_numpy()
)

orders.loc[~utc_mask, "created_ist"] = (
    pd.to_datetime(
        orders.loc[~utc_mask, "created_at"],
        errors="coerce"
    ).to_numpy()
)

orders["city_clean"] = clean_city(orders["city"])


# ------------------------------------------------
# 3. REMOVE DUPLICATE ORDER IDs
# ------------------------------------------------

orders = (
    orders.sort_values(
        ["order_id", "is_utc_raw"]
    )
    .drop_duplicates(
        "order_id",
        keep="first"
    )
    .copy()
)

orders["city_clean"] = clean_city(orders["city"])

orders["is_test_clean"] = is_true(orders["is_test"])

orders["status_clean"] = (
    orders["status"].astype(str).str.upper()
)


# ------------------------------------------------
# 4. LINK REFUNDS TO ORIGINAL ORDERS
# ------------------------------------------------

refunds = orders[
    (orders["status_clean"] == "REFUNDED")
    & (~orders["is_test_clean"])
].copy()

refunds["base_order_id"] = (
    refunds["order_id"]
    .astype(str)
    .str.replace(r"-R$", "", regex=True)
)

refunds["refund_gmv"] = pd.to_numeric(
    refunds["gmv"], errors="coerce"
).abs()

refund_by_order = (
    refunds.groupby("base_order_id")["refund_gmv"]
    .sum()
)


# ------------------------------------------------
# 5. CLEAN DELIVERED ORDERS
# ------------------------------------------------

delivered = orders[
    (orders["status_clean"] == "DELIVERED")
    & (~orders["is_test_clean"])
].copy()

delivered["gmv"] = pd.to_numeric(
    delivered["gmv"], errors="coerce"
)

delivered["refund_gmv"] = (
    delivered["order_id"]
    .map(refund_by_order)
    .fillna(0)
)

print("\nCleaned delivered orders:", len(delivered))


# ------------------------------------------------
# 6. Q2: FOUR-CITY NET GMV
# ------------------------------------------------

since_launch = delivered[
    delivered["created_ist"] >= LAUNCH
].copy()

since_launch["net_gmv"] = (
    since_launch["gmv"]
    - since_launch["refund_gmv"]
)

city_gmv = (
    since_launch.groupby("city_clean")
    .agg(
        delivered_orders=("order_id", "count"),
        gross_gmv=("gmv", "sum"),
        refunded_gmv=("refund_gmv", "sum"),
        net_gmv=("net_gmv", "sum")
    )
    .reset_index()
    .sort_values("net_gmv", ascending=False)
)

city_gmv.to_csv(
    OUT / "net_gmv_by_city.csv",
    index=False
)

print("\n========== Q2: NET GMV BY CITY ==========")

print(city_gmv.to_string(index=False))

print("\nCity count:", len(city_gmv))


# ------------------------------------------------
# 7. PREPARE EXPERIMENT USER POPULATION
# ------------------------------------------------

if assignment["customer_id"].duplicated().any():

    raise ValueError(
        "Duplicate customer assignments found. "
        "Investigate before performing randomisation checks."
    )

customers["city_clean"] = clean_city(customers["city"])

assignment = assignment.merge(
    customers[
        ["customer_id", "city_clean", "signup_date"]
    ],
    on="customer_id",
    how="left"
)

print("\n========== EXPERIMENT ASSIGNMENT ==========")

print(
    assignment["experiment_group"]
    .value_counts()
    .to_string()
)


# ------------------------------------------------
# 8. RANDOMISATION CHECK: CITY DISTRIBUTION
# ------------------------------------------------

city_table = pd.crosstab(
    assignment["city_clean"],
    assignment["experiment_group"]
)

city_percent = pd.crosstab(
    assignment["city_clean"],
    assignment["experiment_group"],
    normalize="columns"
) * 100

city_table.to_csv(
    OUT / "randomization_city_counts.csv"
)

city_percent.to_csv(
    OUT / "randomization_city_percentages.csv"
)

chi2, city_p, dof, expected = (
    stats.chi2_contingency(city_table)
)

print("\n========== CITY RANDOMISATION ==========")

print("\nAssigned users by city:")
print(city_table.to_string())

print("\nCity percentages within each group:")
print(city_percent.round(2).to_string())

print("\nChi-square statistic:", round(chi2, 4))
print("Degrees of freedom:", dof)
print("City balance p-value:", city_p)


# ------------------------------------------------
# 9. PRE-LAUNCH CUSTOMER ACTIVITY
# ------------------------------------------------

pre_orders = delivered[
    delivered["created_ist"] < LAUNCH
].copy()

pre_activity = (
    pre_orders.groupby("customer_id")
    .agg(
        pre_orders=("order_id", "count"),
        pre_gmv=("gmv", "sum")
    )
)

users = assignment.merge(
    pre_activity,
    left_on="customer_id",
    right_index=True,
    how="left"
)

users[["pre_orders", "pre_gmv"]] = (
    users[["pre_orders", "pre_gmv"]]
    .fillna(0)
)

control = users[
    users["experiment_group"] == "control"
]

treatment = users[
    users["experiment_group"] == "free_delivery"
]


# ------------------------------------------------
# 10. COMPARE PRE-LAUNCH ORDER FREQUENCY
# ------------------------------------------------

order_balance = welch_comparison(
    treatment["pre_orders"],
    control["pre_orders"]
)

gmv_balance = welch_comparison(
    treatment["pre_gmv"],
    control["pre_gmv"]
)

balance_results = pd.DataFrame([
    {
        "baseline_metric": "Pre-launch delivered orders per user",
        **order_balance
    },
    {
        "baseline_metric": "Pre-launch gross GMV per user",
        **gmv_balance
    }
])

balance_results.to_csv(
    OUT / "randomization_preperiod_balance.csv",
    index=False
)

print("\n========== PRE-LAUNCH BALANCE ==========")

print(balance_results.to_string(index=False))


# ------------------------------------------------
# 11. CHECK SIGNUP DATE BALANCE
# ------------------------------------------------

users["signup_date"] = pd.to_datetime(
    users["signup_date"],
    errors="coerce"
)

users["signup_age_days"] = (
    LAUNCH - users["signup_date"]
).dt.days

signup_control = users.loc[
    users["experiment_group"] == "control",
    "signup_age_days"
].dropna()

signup_treatment = users.loc[
    users["experiment_group"] == "free_delivery",
    "signup_age_days"
].dropna()

if len(signup_control) > 1 and len(signup_treatment) > 1:

    signup_balance = welch_comparison(
        signup_treatment,
        signup_control
    )

    print("\nSignup age balance:")
    print(signup_balance)


# ------------------------------------------------
# 12. FINAL SUMMARY
# ------------------------------------------------

print("\n========== FINAL CHECK SUMMARY ==========")

print("Raw orders:", len(pd.read_csv(
    zipfile.ZipFile(ZIP_PATH).open("orders.csv"),
    usecols=["order_id"]
)))

print("Raw UTC timestamps:", int(utc_mask.sum()))

print("Duplicate rows removed:", int(
    pd.read_csv(
        zipfile.ZipFile(ZIP_PATH).open("orders.csv"),
        usecols=["order_id"]
    )["order_id"].duplicated().sum()
))

print("Clean delivered orders:", len(delivered))

print("Launch delivered orders:", len(since_launch))

print("City balance p-value:", city_p)

print(
    "Pre-launch order frequency p-value:",
    order_balance["p_value"]
)

print(
    "Pre-launch GMV p-value:",
    gmv_balance["p_value"]
)

print("\nFiles saved in:", OUT)
print("\nFinal checks completed.")
