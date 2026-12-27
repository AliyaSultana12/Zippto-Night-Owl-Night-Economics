
-- ============================================================
-- ZIPPTO NIGHT OWL
-- Complete DuckDB SQL Query Pack
-- All timestamps analyzed in Asia/Kolkata (IST)
-- Night = 00:00 to 03:59 IST
-- Launch = 28 September 2026
-- ============================================================


-- ============================================================
-- SECTION 1: LOAD AND STANDARDIZE RAW TABLES
-- ============================================================

CREATE OR REPLACE TEMP VIEW raw_orders AS
SELECT *
FROM read_csv(
    'data/raw/orders.csv',
    header = true,
    all_varchar = true
);


CREATE OR REPLACE TEMP VIEW raw_customers AS
SELECT *
FROM read_csv(
    'data/raw/customers.csv',
    header = true,
    all_varchar = true
);


CREATE OR REPLACE TEMP VIEW raw_stores AS
SELECT *
FROM read_csv(
    'data/raw/stores.csv',
    header = true,
    all_varchar = true
);


CREATE OR REPLACE TEMP VIEW raw_riders AS
SELECT *
FROM read_csv(
    'data/raw/riders.csv',
    header = true,
    all_varchar = true
);


CREATE OR REPLACE TEMP VIEW raw_assignments AS
SELECT *
FROM read_csv(
    'data/raw/experiment_assignment.csv',
    header = true,
    all_varchar = true
);


CREATE OR REPLACE TEMP VIEW raw_rider_costs AS
SELECT *
FROM read_csv(
    'data/raw/cost_rider_by_hour.csv',
    header = true,
    all_varchar = true
);


-- ============================================================
-- SECTION 2: COST PARAMETERS
-- ============================================================

CREATE OR REPLACE TEMP VIEW cost_parameters AS
SELECT
    CAST(gross_margin_on_goods AS DOUBLE)
        AS gross_margin_rate,

    CAST(packaging_cost_per_order AS DOUBLE)
        AS packaging_cost,

    CAST(
        night_store_cost_per_store_per_night_inr
        AS DOUBLE
    ) AS night_store_cost

FROM read_json_auto('data/raw/cost_sheet.json');


-- ============================================================
-- SECTION 3: TIMESTAMP CONVERSION AND CITY CLEANING
-- ============================================================

CREATE OR REPLACE TEMP VIEW staged_orders AS

SELECT
    order_id,
    customer_id,
    store_id,
    rider_id,

    city,

    CASE
        WHEN LOWER(TRIM(city)) IN (
            'bengaluru', 'bangalore', 'blr'
        ) THEN 'Bengaluru'

        WHEN LOWER(TRIM(city)) IN (
            'mumbai', 'bombay'
        ) THEN 'Mumbai'

        WHEN LOWER(TRIM(city)) IN (
            'gurugram', 'gurgaon'
        ) THEN 'Gurugram'

        WHEN LOWER(TRIM(city)) IN (
            'hyderabad', 'hyd'
        ) THEN 'Hyderabad'

        ELSE NULL
    END AS city_clean,

    created_at,

    ENDS_WITH(TRIM(created_at), 'Z')
        AS is_utc_raw,

    CASE
        WHEN ENDS_WITH(TRIM(created_at), 'Z')
        THEN
            TRY_CAST(
                REPLACE(
                    REPLACE(TRIM(created_at), 'T', ' '),
                    'Z',
                    ''
                ) AS TIMESTAMP
            ) + INTERVAL '5 hours 30 minutes'

        ELSE TRY_CAST(created_at AS TIMESTAMP)
    END AS created_ist,

    source_system,

    UPPER(TRIM(status)) AS status,

    TRY_CAST(gmv AS DOUBLE) AS gmv,

    TRY_CAST(discount AS DOUBLE) AS discount,

    TRY_CAST(delivery_fee AS DOUBLE) AS delivery_fee,

    promo_code,

    TRY_CAST(promised_minutes AS DOUBLE)
        AS promised_minutes,

    TRY_CAST(delivered_minutes AS DOUBLE)
        AS delivered_minutes,

    COALESCE(TRY_CAST(is_test AS BOOLEAN), FALSE)
        AS is_test

FROM raw_orders;


-- ============================================================
-- SECTION 4: DEDUPLICATION
-- ============================================================

CREATE OR REPLACE TEMP VIEW deduplicated_orders AS

SELECT
    order_id,
    customer_id,
    store_id,
    rider_id,
    city,
    city_clean,
    created_at,
    is_utc_raw,
    created_ist,
    source_system,
    status,
    gmv,
    discount,
    delivery_fee,
    promo_code,
    promised_minutes,
    delivered_minutes,
    is_test

FROM (
    SELECT
        *,

        ROW_NUMBER() OVER (
            PARTITION BY order_id

            ORDER BY
                is_utc_raw ASC,

                CASE
                    WHEN LOWER(source_system) = 'app'
                    THEN 0
                    ELSE 1
                END ASC

        ) AS row_number

    FROM staged_orders
)

WHERE row_number = 1;


-- ============================================================
-- SECTION 5: REMOVE TEST ORDERS
-- ============================================================

CREATE OR REPLACE TEMP VIEW clean_orders AS

SELECT *

FROM deduplicated_orders

WHERE is_test = FALSE;


-- ============================================================
-- SECTION 6: REFUND LINKING
-- ============================================================

CREATE OR REPLACE TEMP VIEW refund_events AS

SELECT
    REGEXP_REPLACE(
        order_id,
        '-R$',
        ''
    ) AS base_order_id,

    ABS(gmv) AS refund_gmv

FROM clean_orders

WHERE status = 'REFUNDED';


CREATE OR REPLACE TEMP VIEW refunds_by_order AS

SELECT
    base_order_id,

    SUM(refund_gmv) AS refund_gmv

FROM refund_events

GROUP BY base_order_id;


-- ============================================================
-- SECTION 7: DELIVERED ORDERS WITH REFUNDS
-- ============================================================

CREATE OR REPLACE TEMP VIEW delivered_orders AS

SELECT

    d.*,

    COALESCE(r.refund_gmv, 0)
        AS refund_gmv,

    d.gmv - COALESCE(r.refund_gmv, 0)
        AS net_gmv

FROM clean_orders d

LEFT JOIN refunds_by_order r

    ON d.order_id = r.base_order_id

WHERE d.status = 'DELIVERED';


-- ============================================================
-- SECTION 8: ORDERS SINCE LAUNCH
-- ============================================================

CREATE OR REPLACE TEMP VIEW delivered_since_launch AS

SELECT

    *,

    EXTRACT(HOUR FROM created_ist)
        AS hour,

    CASE
        WHEN EXTRACT(HOUR FROM created_ist) < 4
        THEN 'Night'
        ELSE 'Day'
    END AS band

FROM delivered_orders

WHERE created_ist >=
    TIMESTAMP '2026-09-28 00:00:00';


-- ============================================================
-- SECTION 9: RIDER COSTS
-- ============================================================

CREATE OR REPLACE TEMP VIEW rider_costs AS

SELECT

    TRY_CAST(hour AS INTEGER) AS hour,

    TRY_CAST(rider_cost_per_order AS DOUBLE)
        AS rider_cost

FROM raw_rider_costs;


-- ============================================================
-- SECTION 10: STORE COSTS
-- ============================================================

CREATE OR REPLACE TEMP VIEW normalized_stores AS

SELECT

    store_id,

    CASE
        WHEN LOWER(TRIM(city)) IN (
            'bengaluru', 'bangalore', 'blr'
        ) THEN 'Bengaluru'

        WHEN LOWER(TRIM(city)) IN (
            'mumbai', 'bombay'
        ) THEN 'Mumbai'

        WHEN LOWER(TRIM(city)) IN (
            'gurugram', 'gurgaon'
        ) THEN 'Gurugram'

        WHEN LOWER(TRIM(city)) IN (
            'hyderabad', 'hyd'
        ) THEN 'Hyderabad'

        ELSE NULL
    END AS city_clean,

    TRY_CAST(night_enabled AS BOOLEAN)
        AS night_enabled

FROM raw_stores;


CREATE OR REPLACE TEMP VIEW analysis_period AS

SELECT

    DATE_DIFF(
        'day',

        DATE '2026-09-28',

        MAX(CAST(created_ist AS DATE))

    ) + 1 AS analysis_nights

FROM delivered_since_launch;


CREATE OR REPLACE TEMP VIEW city_store_costs AS

SELECT

    s.city_clean,

    COUNT(*) FILTER (
        WHERE s.night_enabled = TRUE
    ) AS enabled_night_stores,

    COUNT(*) FILTER (
        WHERE s.night_enabled = TRUE
    )
    *
    p.analysis_nights
    *
    c.night_store_cost AS total_night_store_cost

FROM normalized_stores s

CROSS JOIN analysis_period p

CROSS JOIN cost_parameters c

GROUP BY
    s.city_clean,
    p.analysis_nights,
    c.night_store_cost;


CREATE OR REPLACE TEMP VIEW city_night_order_counts AS

SELECT

    city_clean,

    COUNT(*) AS night_orders

FROM delivered_since_launch

WHERE band = 'Night'

GROUP BY city_clean;


-- ============================================================
-- SECTION 11: CONTRIBUTION MARGIN BUILD-UP
-- ============================================================

CREATE OR REPLACE TEMP VIEW delivered_economics AS

SELECT

    d.*,

    c.gross_margin_rate
        * (
            d.gmv
            - d.discount
            - d.refund_gmv
        )
        + d.delivery_fee AS net_revenue,

    COALESCE(r.rider_cost, 0)
        AS rider_cost,

    c.packaging_cost
        AS packaging_cost,

    COALESCE(r.rider_cost, 0)
        + c.packaging_cost AS variable_cost,

    CASE
        WHEN d.band = 'Night'

        THEN
            COALESCE(s.total_night_store_cost, 0)
            /
            NULLIF(n.night_orders, 0)

        ELSE 0

    END AS fixed_store_cost_alloc,

    (
        c.gross_margin_rate
        * (
            d.gmv
            - d.discount
            - d.refund_gmv
        )
        + d.delivery_fee
    )
    -
    COALESCE(r.rider_cost, 0)
    -
    c.packaging_cost
    -
    CASE
        WHEN d.band = 'Night'
        THEN
            COALESCE(s.total_night_store_cost, 0)
            /
            NULLIF(n.night_orders, 0)
        ELSE 0
    END AS contribution_margin

FROM delivered_since_launch d

LEFT JOIN rider_costs r
    ON d.hour = r.hour

LEFT JOIN city_store_costs s
    ON d.city_clean = s.city_clean

LEFT JOIN city_night_order_counts n
    ON d.city_clean = n.city_clean

CROSS JOIN cost_parameters c;


-- ============================================================
-- QUESTION 1
-- CLEANED DELIVERED ORDERS ACROSS ALL 16 WEEKS
-- ============================================================

SELECT

    COUNT(*) AS cleaned_delivered_orders

FROM delivered_orders;


-- ============================================================
-- QUESTION 2
-- NET GMV BY CITY SINCE LAUNCH
-- ============================================================

SELECT

    city_clean,

    COUNT(*) AS delivered_orders,

    ROUND(SUM(gmv), 2) AS gross_gmv,

    ROUND(SUM(refund_gmv), 2) AS refunded_gmv,

    ROUND(SUM(net_gmv), 2) AS net_gmv

FROM delivered_since_launch

GROUP BY city_clean

ORDER BY net_gmv DESC;


-- ============================================================
-- QUESTION 3
-- NIGHT ORDER SHARE
-- ============================================================

SELECT

    COUNT(*) AS total_delivered_orders,

    COUNT(*) FILTER (
        WHERE band = 'Night'
    ) AS night_orders,

    ROUND(
        100.0 *
        COUNT(*) FILTER (
            WHERE band = 'Night'
        )
        / NULLIF(COUNT(*), 0),
        2
    ) AS night_share_percentage

FROM delivered_since_launch;


-- ============================================================
-- QUESTION 4
-- AVERAGE ORDER VALUE: NIGHT VS DAY
-- ============================================================

SELECT

    band,

    COUNT(*) AS delivered_orders,

    ROUND(AVG(gmv), 2) AS average_order_value

FROM delivered_since_launch

GROUP BY band

ORDER BY band;


-- ============================================================
-- QUESTION 5
-- ON-TIME DELIVERY PERCENTAGE
-- ============================================================

SELECT

    band,

    COUNT(*) AS delivered_orders,

    COUNT(*) FILTER (
        WHERE delivered_minutes <= promised_minutes
    ) AS on_time_orders,

    ROUND(
        100.0 *
        COUNT(*) FILTER (
            WHERE delivered_minutes <= promised_minutes
        )
        / NULLIF(COUNT(*), 0),
        2
    ) AS on_time_percentage

FROM delivered_since_launch

GROUP BY band

ORDER BY band;


-- ============================================================
-- QUESTION 6
-- CONTRIBUTION MARGIN: NIGHT VS DAY
-- ============================================================

SELECT

    band,

    COUNT(*) AS orders,

    ROUND(SUM(gmv), 2) AS gross_gmv,

    ROUND(SUM(refund_gmv), 2) AS refunded_gmv,

    ROUND(SUM(net_revenue), 2) AS net_revenue,

    ROUND(SUM(rider_cost), 2) AS rider_cost,

    ROUND(SUM(packaging_cost), 2) AS packaging_cost,

    ROUND(SUM(fixed_store_cost_alloc), 2)
        AS allocated_night_store_cost,

    ROUND(SUM(contribution_margin), 2)
        AS total_contribution_margin,

    ROUND(AVG(contribution_margin), 2)
        AS contribution_margin_per_order

FROM delivered_economics

GROUP BY band

ORDER BY band;


-- ============================================================
-- QUESTION 7
-- CITY WITH MOST NEGATIVE NIGHT CONTRIBUTION
-- ============================================================

SELECT

    city_clean,

    COUNT(*) AS night_orders,

    ROUND(
        SUM(contribution_margin), 2
    ) AS total_night_contribution,

    ROUND(
        AVG(contribution_margin), 2
    ) AS contribution_margin_per_night_order

FROM delivered_economics

WHERE band = 'Night'

GROUP BY city_clean

ORDER BY contribution_margin_per_night_order ASC

LIMIT 1;


-- ============================================================
-- QUESTION 8
-- NIGHT CUSTOMER REPEAT RATE
-- ============================================================

WITH customer_night_orders AS (

    SELECT

        customer_id,

        COUNT(*) AS night_order_count

    FROM delivered_since_launch

    WHERE band = 'Night'

    GROUP BY customer_id

)

SELECT

    COUNT(*) AS night_customers,

    COUNT(*) FILTER (
        WHERE night_order_count >= 2
    ) AS repeat_night_customers,

    ROUND(
        100.0 *
        COUNT(*) FILTER (
            WHERE night_order_count >= 2
        )
        / NULLIF(COUNT(*), 0),
        2
    ) AS night_repeat_rate

FROM customer_night_orders;


-- ============================================================
-- QUESTION 9
-- REFUND RATE: NIGHT VS DAY
-- ============================================================

SELECT

    band,

    ROUND(SUM(gmv), 2) AS gross_gmv,

    ROUND(SUM(refund_gmv), 2) AS refunded_gmv,

    ROUND(
        100.0 * SUM(refund_gmv)
        / NULLIF(SUM(gmv), 0),
        2
    ) AS refund_rate_percentage

FROM delivered_since_launch

GROUP BY band

ORDER BY band;


-- ============================================================
-- QUESTION 10
-- DUPLICATE RAW ORDER ROWS REMOVED
-- ============================================================

SELECT

    COUNT(*) AS raw_order_rows,

    COUNT(DISTINCT order_id) AS unique_order_ids,

    COUNT(*) - COUNT(DISTINCT order_id)
        AS duplicate_rows_removed

FROM raw_orders;


-- ============================================================
-- QUESTION 11
-- RAW UTC TIMESTAMP COUNT
-- ============================================================

SELECT

    COUNT(*) AS raw_order_rows,

    COUNT(*) FILTER (
        WHERE ENDS_WITH(TRIM(created_at), 'Z')
    ) AS raw_utc_timestamp_rows

FROM raw_orders;


-- ============================================================
-- SECTION 12: EXPERIMENT ASSIGNMENTS
-- ============================================================

CREATE OR REPLACE TEMP VIEW clean_assignment AS

SELECT

    a.customer_id,

    LOWER(TRIM(a.experiment_group))
        AS experiment_group,

    c.city_clean,

    TRY_CAST(a.assigned_at AS DATE)
        AS assigned_date,

    TRY_CAST(c.signup_date AS DATE)
        AS signup_date

FROM raw_assignments a

LEFT JOIN (
    SELECT

        customer_id,

        CASE
            WHEN LOWER(TRIM(city)) IN (
                'bengaluru', 'bangalore', 'blr'
            ) THEN 'Bengaluru'

            WHEN LOWER(TRIM(city)) IN (
                'mumbai', 'bombay'
            ) THEN 'Mumbai'

            WHEN LOWER(TRIM(city)) IN (
                'gurugram', 'gurgaon'
            ) THEN 'Gurugram'

            WHEN LOWER(TRIM(city)) IN (
                'hyderabad', 'hyd'
            ) THEN 'Hyderabad'

            ELSE NULL
        END AS city_clean,

        signup_date

    FROM raw_customers

) c

ON a.customer_id = c.customer_id;


-- ============================================================
-- SECTION 13: USER-LEVEL EXPERIMENT OUTCOMES
-- ALL ASSIGNED USERS INCLUDING ZERO-ORDER USERS
-- ============================================================

CREATE OR REPLACE TEMP VIEW assignment_city_counts AS

SELECT

    city_clean,

    COUNT(DISTINCT customer_id)
        AS assigned_users_in_city

FROM clean_assignment

GROUP BY city_clean;


CREATE OR REPLACE TEMP VIEW experiment_user_metrics AS

WITH order_metrics AS (

    SELECT

        customer_id,

        COUNT(*) FILTER (
            WHERE band = 'Night'
        ) AS night_orders,

        COUNT(*) AS all_orders,

        COALESCE(
            SUM(gmv) FILTER (
                WHERE band = 'Night'
            ), 0
        ) AS night_gmv,

        COALESCE(
            SUM(net_revenue) FILTER (
                WHERE band = 'Night'
            ), 0
        ) AS night_net_revenue,

        COALESCE(
            SUM(variable_cost) FILTER (
                WHERE band = 'Night'
            ), 0
        ) AS night_variable_cost

    FROM delivered_economics

    GROUP BY customer_id

)

SELECT

    a.customer_id,

    a.experiment_group,

    a.city_clean,

    COALESCE(o.night_orders, 0)
        AS night_orders,

    COALESCE(o.all_orders, 0)
        AS all_orders,

    COALESCE(o.night_gmv, 0)
        AS night_gmv,

    COALESCE(o.night_net_revenue, 0)
        AS night_net_revenue,

    COALESCE(o.night_variable_cost, 0)
        AS night_variable_cost,

    COALESCE(s.total_night_store_cost, 0)
    /
    NULLIF(c.assigned_users_in_city, 0)
        AS fixed_store_cost_per_assigned_user,

    COALESCE(o.night_net_revenue, 0)

    - COALESCE(o.night_variable_cost, 0)

    - COALESCE(s.total_night_store_cost, 0)
      / NULLIF(c.assigned_users_in_city, 0)

        AS night_cm_after_fixed_cost

FROM clean_assignment a

LEFT JOIN order_metrics o
    ON a.customer_id = o.customer_id

LEFT JOIN assignment_city_counts c
    ON a.city_clean = c.city_clean

LEFT JOIN city_store_costs s
    ON a.city_clean = s.city_clean;


-- ============================================================
-- QUESTION 12
-- NIGHT ORDERS PER ASSIGNED USER
-- ============================================================

SELECT

    experiment_group,

    COUNT(*) AS assigned_users,

    SUM(night_orders) AS total_night_orders,

    ROUND(AVG(night_orders), 4)
        AS night_orders_per_assigned_user,

    ROUND(
        AVG(night_orders) * 100.0,
        4
    ) AS night_orders_per_100_assigned_users,

    ROUND(AVG(night_gmv), 2)
        AS night_gmv_per_assigned_user,

    ROUND(AVG(night_cm_after_fixed_cost), 2)
        AS night_cm_per_assigned_user

FROM experiment_user_metrics

GROUP BY experiment_group

ORDER BY experiment_group;


-- ============================================================
-- SECTION 14: EXPERIMENT CONVERSION AND AOV
-- ============================================================

SELECT

    experiment_group,

    COUNT(*) AS assigned_users,

    COUNT(*) FILTER (
        WHERE night_orders > 0
    ) AS night_converted_users,

    ROUND(
        100.0 *
        COUNT(*) FILTER (
            WHERE night_orders > 0
        )
        / COUNT(*),
        4
    ) AS night_conversion_percentage,

    COUNT(*) FILTER (
        WHERE all_orders > 0
    ) AS any_order_converted_users,

    ROUND(
        100.0 *
        COUNT(*) FILTER (
            WHERE all_orders > 0
        )
        / COUNT(*),
        4
    ) AS all_order_conversion_percentage,

    ROUND(
        AVG(night_orders), 4
    ) AS night_orders_per_user,

    ROUND(
        AVG(night_gmv), 2
    ) AS night_gmv_per_user,

    ROUND(
        AVG(night_cm_after_fixed_cost), 2
    ) AS night_cm_per_user

FROM experiment_user_metrics

GROUP BY experiment_group

ORDER BY experiment_group;


-- ============================================================
-- SECTION 15: PURCHASER-ONLY CUSTOMER AOV
-- ============================================================

SELECT

    experiment_group,

    COUNT(*) AS night_purchasers,

    ROUND(
        AVG(
            night_gmv / NULLIF(night_orders, 0)
        ),
        2
    ) AS average_customer_night_aov

FROM experiment_user_metrics

WHERE night_orders > 0

GROUP BY experiment_group

ORDER BY experiment_group;


-- ============================================================
-- SECTION 16: CITY RANDOMISATION BALANCE
-- ============================================================

SELECT

    city_clean,

    experiment_group,

    COUNT(*) AS assigned_users,

    ROUND(
        100.0 * COUNT(*)
        / SUM(COUNT(*)) OVER (
            PARTITION BY experiment_group
        ),
        2
    ) AS percentage_within_group

FROM clean_assignment

GROUP BY
    city_clean,
    experiment_group

ORDER BY
    city_clean,
    experiment_group;


-- ============================================================
-- SECTION 17: PRE-LAUNCH CUSTOMER ACTIVITY
-- ============================================================

CREATE OR REPLACE TEMP VIEW prelaunch_user_metrics AS

WITH baseline AS (

    SELECT

        customer_id,

        COUNT(*) AS prelaunch_orders,

        SUM(gmv) AS prelaunch_gmv

    FROM delivered_orders

    WHERE created_ist <
        TIMESTAMP '2026-09-28 00:00:00'

    GROUP BY customer_id

)

SELECT

    a.customer_id,

    a.experiment_group,

    a.city_clean,

    a.signup_date,

    DATE_DIFF(
        'day',
        a.signup_date,
        DATE '2026-09-28'
    ) AS signup_age_days,

    COALESCE(b.prelaunch_orders, 0)
        AS prelaunch_orders,

    COALESCE(b.prelaunch_gmv, 0)
        AS prelaunch_gmv

FROM clean_assignment a

LEFT JOIN baseline b

    ON a.customer_id = b.customer_id;


SELECT

    experiment_group,

    COUNT(*) AS assigned_users,

    ROUND(AVG(prelaunch_orders), 4)
        AS average_prelaunch_orders_per_user,

    ROUND(AVG(prelaunch_gmv), 2)
        AS average_prelaunch_gmv_per_user,

    ROUND(AVG(signup_age_days), 2)
        AS average_signup_age_days

FROM prelaunch_user_metrics

GROUP BY experiment_group

ORDER BY experiment_group;


-- ============================================================
-- SECTION 18: WEEKLY NOVELTY EFFECT
-- ============================================================

WITH weekly_orders AS (

    SELECT

        DATE_TRUNC(
            'week',
            d.created_ist
        )::DATE AS week_start,

        a.experiment_group,

        COUNT(*) AS night_orders

    FROM delivered_since_launch d

    INNER JOIN clean_assignment a

        ON d.customer_id = a.customer_id

    WHERE d.band = 'Night'

    GROUP BY
        week_start,
        a.experiment_group

),

group_sizes AS (

    SELECT

        experiment_group,

        COUNT(*) AS assigned_users

    FROM clean_assignment

    GROUP BY experiment_group

)

SELECT

    w.week_start,

    w.experiment_group,

    w.night_orders,

    g.assigned_users,

    ROUND(
        1.0 * w.night_orders
        / NULLIF(g.assigned_users, 0),
        4
    ) AS night_orders_per_assigned_user

FROM weekly_orders w

INNER JOIN group_sizes g

    ON w.experiment_group = g.experiment_group

ORDER BY
    w.week_start,
    w.experiment_group;


-- ============================================================
-- SECTION 19: CITY AND HOUR CONTRIBUTION MARGIN
-- M2 SUPPORTING DETAIL
-- ============================================================

SELECT

    city_clean,

    band,

    hour,

    COUNT(*) AS orders,

    ROUND(SUM(net_revenue), 2)
        AS net_revenue,

    ROUND(SUM(rider_cost), 2)
        AS rider_cost,

    ROUND(SUM(packaging_cost), 2)
        AS packaging_cost,

    ROUND(SUM(fixed_store_cost_alloc), 2)
        AS allocated_store_cost,

    ROUND(SUM(contribution_margin), 2)
        AS contribution_margin,

    ROUND(AVG(contribution_margin), 2)
        AS contribution_margin_per_order

FROM delivered_economics

GROUP BY
    city_clean,
    band,
    hour

ORDER BY
    city_clean,
    hour;


-- ============================================================
-- SECTION 20: DATA QUALITY RECONCILIATION
-- ============================================================

SELECT

    COUNT(*) AS raw_order_rows,

    COUNT(DISTINCT order_id)
        AS unique_order_ids,

    COUNT(*) - COUNT(DISTINCT order_id)
        AS duplicate_rows_removed,

    COUNT(*) FILTER (
        WHERE ENDS_WITH(TRIM(created_at), 'Z')
    ) AS raw_utc_rows,

    COUNT(*) FILTER (
        WHERE COALESCE(
            TRY_CAST(is_test AS BOOLEAN),
            FALSE
        ) = TRUE
    ) AS raw_test_rows

FROM raw_orders;


-- ============================================================
-- END OF ZIPTTO NIGHT OWL SQL QUERY PACK
-- ============================================================
