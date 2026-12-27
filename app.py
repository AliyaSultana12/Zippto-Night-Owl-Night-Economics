
import streamlit as st
import pandas as pd
import numpy as np
from pathlib import Path
from scipy import stats

# --------------------------------------------------
# 1. PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Zippto Night Owl",
    page_icon="🦉",
    layout="wide"
)

ROOT = Path(__file__).parent
OUTPUTS = ROOT / "outputs"

st.title("🦉 Zippto Night Owl — Night Economics")
st.caption(
    "Data analysis of cleaned, delivered orders since "
    "28 September 2026. Night = 00:00–03:59 IST."
)


# --------------------------------------------------
# 2. LOAD DATA
# --------------------------------------------------

@st.cache_data
def load_data():

    orders = pd.read_csv(
        OUTPUTS / "cleaned_delivered_orders_since_launch.csv"
    )

    orders["created_ist"] = pd.to_datetime(
        orders["created_ist"], errors="coerce"
    )

    orders["week"] = (
        orders["created_ist"]
        .dt.to_period("W-SUN")
        .astype(str)
    )

    if "experiment_group" not in orders.columns:
        raise ValueError(
            "experiment_group is missing from the cleaned orders file."
        )

    experiment = pd.read_csv(
        OUTPUTS / "experiment_summary.csv",
        index_col=0
    )

    weekly = pd.read_csv(
        OUTPUTS / "experiment_weekly.csv"
    )

    tests = pd.read_csv(
        OUTPUTS / "experiment_tests.csv"
    )

    user_level_path = OUTPUTS / "experiment_user_level.csv"

    if user_level_path.exists():
        user_level = pd.read_csv(user_level_path)
    else:
        user_level = pd.DataFrame()

    quality_path = OUTPUTS / "data_quality_audit.csv"

    if quality_path.exists():
        quality = pd.read_csv(quality_path)
    else:
        quality = pd.DataFrame()

    return orders, experiment, weekly, tests, user_level, quality


try:
    (
        data,
        experiment,
        weekly,
        tests,
        user_level,
        quality
    ) = load_data()

except Exception as e:
    st.error(f"Unable to load project data: {e}")
    st.info(
        "Check that the outputs folder exists beside app.py "
        "and contains the required CSV files."
    )
    st.stop()


# --------------------------------------------------
# 3. SIDEBAR FILTERS
# --------------------------------------------------

st.sidebar.title("🔎 Dashboard Filters")

cities = sorted(
    data["city_clean"].dropna().unique().tolist()
)

bands = ["Night", "Day"]

weeks = sorted(
    data["week"].dropna().unique().tolist()
)

experiment_groups = sorted(
    data["experiment_group"].dropna().unique().tolist()
)

selected_cities = st.sidebar.multiselect(
    "City",
    options=cities,
    default=cities
)

selected_bands = st.sidebar.multiselect(
    "Hour band",
    options=bands,
    default=bands
)

selected_weeks = st.sidebar.multiselect(
    "Week",
    options=weeks,
    default=weeks
)

selected_group = st.sidebar.selectbox(
    "Experiment group",
    options=["All"] + experiment_groups
)

if st.sidebar.button("Reset filters"):
    st.rerun()


# --------------------------------------------------
# 4. APPLY FILTERS
# --------------------------------------------------

filtered = data[
    data["city_clean"].isin(selected_cities)
    & data["band"].isin(selected_bands)
    & data["week"].isin(selected_weeks)
].copy()

if selected_group != "All":
    filtered = filtered[
        filtered["experiment_group"] == selected_group
    ].copy()


# --------------------------------------------------
# 5. MAIN KPI CARDS
# --------------------------------------------------

st.header("Business Performance")

total_orders = len(filtered)

total_gmv = filtered["gmv"].sum()

average_order_value = (
    filtered["gmv"].mean()
    if total_orders else 0
)

total_contribution = filtered["contribution_margin"].sum()

contribution_per_order = (
    total_contribution / total_orders
    if total_orders else 0
)

night_orders = filtered[
    filtered["band"] == "Night"
]

night_customer_orders = (
    night_orders.groupby("customer_id").size()
)

night_repeat_rate = (
    (night_customer_orders >= 2).mean() * 100
    if len(night_customer_orders) else 0
)

on_time_rate = (
    (
        filtered["delivered_minutes"]
        <= filtered["promised_minutes"]
    ).mean() * 100
    if total_orders else 0
)

k1, k2, k3 = st.columns(3)
k4, k5, k6 = st.columns(3)

k1.metric("Delivered Orders", f"{total_orders:,}")
k2.metric("Gross Merchandise Value", f"₹{total_gmv:,.0f}")
k3.metric("Average Order Value", f"₹{average_order_value:,.2f}")

k4.metric(
    "Contribution Margin / Order",
    f"₹{contribution_per_order:,.2f}"
)

k5.metric("Night Repeat Rate", f"{night_repeat_rate:.2f}%")

k6.metric("On-Time Delivery", f"{on_time_rate:.2f}%")


# --------------------------------------------------
# 6. NIGHT VS DAY PERFORMANCE
# --------------------------------------------------

st.divider()
st.header("🌙 Night vs Day Performance")

if total_orders:

    band_summary = filtered.groupby("band").agg(
        orders=("order_id", "count"),
        gmv=("gmv", "sum"),
        refunds=("refund_gmv", "sum"),
        contribution=("contribution_margin", "sum"),
        on_time_orders=(
            "delivered_minutes",
            lambda x: (
                x <= filtered.loc[x.index, "promised_minutes"]
            ).sum()
        )
    )

    band_summary["aov"] = (
        band_summary["gmv"] / band_summary["orders"]
    )

    band_summary["contribution_per_order"] = (
        band_summary["contribution"] / band_summary["orders"]
    )

    band_summary["on_time_pct"] = (
        band_summary["on_time_orders"]
        / band_summary["orders"] * 100
    )

    band_summary["refund_rate_pct"] = (
        band_summary["refunds"]
        / band_summary["gmv"] * 100
    )

    st.dataframe(
        band_summary.round(2),
        use_container_width=True
    )

else:
    st.info("No orders match the selected filters.")


# --------------------------------------------------
# 7. ORDERS AND MARGIN BY HOUR
# --------------------------------------------------

st.divider()
st.header("⏰ Orders and Contribution Margin by Hour")

if total_orders:

    hour_summary = filtered.groupby("hour").agg(
        orders=("order_id", "count"),
        gmv=("gmv", "sum"),
        contribution_margin=("contribution_margin", "sum")
    ).reset_index()

    hour_summary["margin_per_order"] = (
        hour_summary["contribution_margin"]
        / hour_summary["orders"]
    )

    left, right = st.columns(2)

    with left:
        st.subheader("Orders by Hour")
        st.dataframe(
            hour_summary[
                ["hour", "orders"]
            ],
            use_container_width=True,
            hide_index=True
        )

    with right:
        st.subheader("Contribution Margin by Hour")
        st.dataframe(
            hour_summary[
                ["hour", "contribution_margin", "margin_per_order"]
            ].round(2),
            use_container_width=True,
            hide_index=True
        )


# --------------------------------------------------
# 8. CITY-WISE ECONOMICS
# --------------------------------------------------

st.divider()
st.header("🏙️ City Economics")

if total_orders:

    city_summary = filtered.groupby("city_clean").agg(
        orders=("order_id", "count"),
        gmv=("gmv", "sum"),
        refunds=("refund_gmv", "sum"),
        contribution=("contribution_margin", "sum")
    ).reset_index()

    city_summary["net_gmv"] = (
        city_summary["gmv"] - city_summary["refunds"]
    )

    city_summary["cm_per_order"] = (
        city_summary["contribution"]
        / city_summary["orders"]
    )

    city_summary = city_summary.sort_values(
        "cm_per_order",
        ascending=True
    )

    st.dataframe(
        city_summary.round(2),
        use_container_width=True,
        hide_index=True
    )


# --------------------------------------------------
# 9. EXPERIMENT SUMMARY
# --------------------------------------------------

st.divider()
st.header("🧪 Experiment Readout")

st.write(
    "Comparison of customers assigned to free delivery "
    "and the control group. This is the full experiment "
    "cohort, independent of the operational dashboard filters."
)

experiment_display = experiment.reset_index()

experiment_display = experiment_display.rename(
    columns={
        "experiment_group": "Experiment Group",
        "assigned_users": "Assigned Users",
        "night_converted_users": "Night Converted Users",
        "night_conversion": "Night Conversion",
        "all_order_conversion": "All-Order Conversion",
        "night_orders": "Night Orders",
        "night_orders_per_assigned_user":
            "Night Orders per Assigned User",
        "night_gmv_per_assigned_user":
            "Night GMV per Assigned User",
        "night_cm_per_assigned_user":
            "Night CM per Assigned User",
        "night_cm_per_order_after_fixed":
            "Night CM per Order"
    }
)

st.dataframe(
    experiment_display.round(4),
    use_container_width=True,
    hide_index=True
)

st.caption(
    "Contribution margin in the experiment includes allocated "
    "night-store fixed costs. The experiment summary uses all "
    "assigned users, including users with zero night orders."
)


# --------------------------------------------------
# 10. STATISTICAL SIGNIFICANCE AND CONFIDENCE INTERVALS
# --------------------------------------------------

st.subheader("📊 Statistical Significance and 95% Confidence Intervals")

test_display = tests.copy()

test_display = test_display.rename(
    columns={
        "metric": "Metric",
        "control_mean": "Control Mean",
        "free_delivery_mean": "Free Delivery Mean",
        "difference_treatment_minus_control":
            "Difference (Free - Control)",
        "ci95_low": "95% CI Lower",
        "ci95_high": "95% CI Upper",
        "p_value": "P-value"
    }
)

if "P-value" in test_display.columns:

    test_display["Significant at 5%"] = np.where(
        test_display["P-value"] < 0.05,
        "Yes",
        "No"
    )

st.dataframe(
    test_display.round(5),
    use_container_width=True,
    hide_index=True
)

st.caption(
    "A p-value below 0.05 indicates statistical significance "
    "under the test assumptions. Confidence intervals describe "
    "uncertainty in the estimated treatment-control difference."
)


# --------------------------------------------------
# 11. ADDITIONAL AOV EXPERIMENT TEST
# --------------------------------------------------

st.subheader("Average Order Value — Experiment Comparison")

def welch_comparison(control_values, treatment_values):

    control_values = pd.Series(
        control_values
    ).dropna().astype(float)

    treatment_values = pd.Series(
        treatment_values
    ).dropna().astype(float)

    if len(control_values) < 2 or len(treatment_values) < 2:
        return None

    control_mean = control_values.mean()
    treatment_mean = treatment_values.mean()

    control_var = control_values.var(ddof=1)
    treatment_var = treatment_values.var(ddof=1)

    control_n = len(control_values)
    treatment_n = len(treatment_values)

    difference = treatment_mean - control_mean

    se_squared = (
        treatment_var / treatment_n
        + control_var / control_n
    )

    if se_squared == 0:
        return None

    standard_error = np.sqrt(se_squared)

    df_num = se_squared ** 2

    df_den = (
        (treatment_var / treatment_n) ** 2
        / (treatment_n - 1)
        +
        (control_var / control_n) ** 2
        / (control_n - 1)
    )

    if df_den == 0:
        return None

    degrees_freedom = df_num / df_den

    critical_value = stats.t.ppf(
        0.975,
        degrees_freedom
    )

    ci_lower = difference - critical_value * standard_error
    ci_upper = difference + critical_value * standard_error

    p_value = stats.ttest_ind(
        treatment_values,
        control_values,
        equal_var=False
    ).pvalue

    return {
        "Control Mean": control_mean,
        "Free Delivery Mean": treatment_mean,
        "Difference": difference,
        "95% CI Lower": ci_lower,
        "95% CI Upper": ci_upper,
        "P-value": p_value,
        "Control Sample Size": control_n,
        "Treatment Sample Size": treatment_n
    }


if not user_level.empty:

    required_columns = {
        "experiment_group",
        "night_orders",
        "night_gmv"
    }

    if required_columns.issubset(user_level.columns):

        buyers = user_level[
            user_level["night_orders"] > 0
        ].copy()

        buyers["customer_aov"] = (
            buyers["night_gmv"]
            / buyers["night_orders"]
        )

        control_aov = buyers.loc[
            buyers["experiment_group"] == "control",
            "customer_aov"
        ]

        treatment_aov = buyers.loc[
            buyers["experiment_group"] == "free_delivery",
            "customer_aov"
        ]

        aov_result = welch_comparison(
            control_aov,
            treatment_aov
        )

        if aov_result:

            st.dataframe(
                pd.DataFrame([aov_result]).round(4),
                use_container_width=True,
                hide_index=True
            )

            st.caption(
                "This additional test compares average customer-level "
                "AOV among users who placed at least one night order. "
                "It is a purchaser-only comparison, not an intent-to-treat "
                "estimate, because the treatment can affect who purchases."
            )

else:

    st.info(
        "The experiment_user_level.csv file is unavailable. "
        "The AOV comparison requires this file."
    )


# --------------------------------------------------
# 12. WEEKLY NOVELTY EFFECT
# --------------------------------------------------

st.divider()
st.header("📈 Weekly Experiment Results")

if not weekly.empty:

    weekly_display = weekly.copy()

    weekly_display = weekly_display.rename(
        columns={
            "week_start": "Week Starting",
            "control_per_user": "Control Orders per User",
            "free_delivery_per_user":
                "Free Delivery Orders per User",
            "lift_pct": "Frequency Lift (%)"
        }
    )

    st.dataframe(
        weekly_display.round(4),
        use_container_width=True,
        hide_index=True
    )

    if "lift_pct" in weekly.columns:

        first_lift = weekly.iloc[0]["lift_pct"]
        last_lift = weekly.iloc[-1]["lift_pct"]

        col1, col2 = st.columns(2)

        col1.metric(
            "Week 1 Frequency Lift",
            f"{first_lift:.2f}%"
        )

        col2.metric(
            "Week 8 Frequency Lift",
            f"{last_lift:.2f}%"
        )

        st.info(
            "Compare early and later weeks to assess whether "
            "the promotional effect is sustained or fades over time."
        )


# --------------------------------------------------
# 13. DATA QUALITY AUDIT
# --------------------------------------------------

st.divider()
st.header("🧹 Data Quality Audit")

if not quality.empty:

    st.dataframe(
        quality,
        use_container_width=True,
        hide_index=True
    )

else:
    st.warning(
        "Data quality audit file was not found in outputs."
    )


# --------------------------------------------------
# 14. ORDER-LEVEL DRILL DOWN
# --------------------------------------------------

st.divider()
st.header("🔍 Order-Level Drill Down")

if total_orders:

    drill_columns = [
        "order_id",
        "customer_id",
        "city_clean",
        "created_ist",
        "hour",
        "band",
        "experiment_group",
        "gmv",
        "discount",
        "delivery_fee",
        "refund_gmv",
        "net_revenue",
        "rider_cost",
        "packaging_cost",
        "fixed_store_cost_alloc",
        "contribution_margin",
        "promised_minutes",
        "delivered_minutes"
    ]

    available_columns = [
        col for col in drill_columns
        if col in filtered.columns
    ]

    drill_data = filtered[
        available_columns
    ].sort_values(
        "created_ist",
        ascending=False
    )

    st.caption(
        f"Showing the latest 500 of {len(drill_data):,} "
        "orders matching your filters."
    )

    st.dataframe(
        drill_data.head(500).round(2),
        use_container_width=True,
        hide_index=True
    )

    csv_data = drill_data.to_csv(
        index=False
    ).encode("utf-8")

    st.download_button(
        label="Download filtered orders CSV",
        data=csv_data,
        file_name="zippto_filtered_orders.csv",
        mime="text/csv"
    )

else:

    st.info(
        "No order records are available for the selected filters."
    )


# --------------------------------------------------
# 15. FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "Zippto Night Owl | Data Analyst (Gen AI) Project | "
    "Analysis based on the supplied dataset | "
    "Night window: 00:00–04:00 IST"
)
