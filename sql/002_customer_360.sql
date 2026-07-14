CREATE OR ALTER VIEW customer_analytics.vw_customer_360
AS
SELECT
    customer_id,
    country_code,
    customer_status,
    first_order_at_utc,
    last_order_at_utc,
    lifetime_orders,
    lifetime_net_revenue,
    subscription_status,
    plan_code,
    renewal_at_utc,
    sessions_30d,
    last_activity_date,
    support_tickets_90d,
    avg_resolution_hours_90d,
    feature_snapshot_at_utc,
    CASE
        WHEN subscription_status = 'cancelled' THEN 'high'
        WHEN sessions_30d = 0 AND last_activity_date < DATEADD(DAY, -30, CAST(SYSUTCDATETIME() AS DATE)) THEN 'high'
        WHEN sessions_30d <= 2 OR support_tickets_90d >= 3 THEN 'medium'
        ELSE 'low'
    END AS churn_indicator
FROM customer_analytics.customer_360_stage;
GO

CREATE OR ALTER VIEW customer_analytics.vw_marketing_activation
AS
SELECT
    customer_id,
    country_code,
    subscription_status,
    plan_code,
    lifetime_net_revenue,
    sessions_30d
FROM customer_analytics.customer_360_stage
WHERE
    consent_marketing = 1
    AND customer_status = 'active';
GO
