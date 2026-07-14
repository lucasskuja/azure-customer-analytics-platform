# Databricks notebook source
from pyspark.sql import DataFrame
from pyspark.sql import functions as F


def build_customer_360(
    customers: DataFrame,
    orders: DataFrame,
    subscriptions: DataFrame,
    engagement: DataFrame,
    support: DataFrame,
) -> DataFrame:
    """Build one reproducible, analytics-safe row per canonical customer."""
    order_metrics = orders.groupBy("customer_id").agg(
        F.min("order_at_utc").alias("first_order_at_utc"),
        F.max("order_at_utc").alias("last_order_at_utc"),
        F.countDistinct("order_id").alias("lifetime_orders"),
        F.sum("net_revenue_base_currency").alias("lifetime_net_revenue"),
    )
    subscription_state = subscriptions.where(F.col("is_current")).select(
        "customer_id",
        F.col("status").alias("subscription_status"),
        "plan_code",
        "renewal_at_utc",
    )
    engagement_30d = engagement.where(F.col("activity_date") >= F.date_sub(F.current_date(), 30)).groupBy(
        "customer_id"
    ).agg(
        F.sum("session_count").alias("sessions_30d"),
        F.max("activity_date").alias("last_activity_date"),
    )
    support_90d = support.where(F.col("created_at_utc") >= F.date_sub(F.current_timestamp(), 90)).groupBy(
        "customer_id"
    ).agg(
        F.countDistinct("ticket_id").alias("support_tickets_90d"),
        F.avg("resolution_hours").alias("avg_resolution_hours_90d"),
    )

    return (
        customers.alias("c")
        .join(order_metrics, "customer_id", "left")
        .join(subscription_state, "customer_id", "left")
        .join(engagement_30d, "customer_id", "left")
        .join(support_90d, "customer_id", "left")
        .select(
            "customer_id",
            "country_code",
            "status",
            "consent_marketing",
            "first_order_at_utc",
            "last_order_at_utc",
            F.coalesce("lifetime_orders", F.lit(0)).alias("lifetime_orders"),
            F.coalesce("lifetime_net_revenue", F.lit(0.0)).alias("lifetime_net_revenue"),
            "subscription_status",
            "plan_code",
            "renewal_at_utc",
            F.coalesce("sessions_30d", F.lit(0)).alias("sessions_30d"),
            "last_activity_date",
            F.coalesce("support_tickets_90d", F.lit(0)).alias("support_tickets_90d"),
            "avg_resolution_hours_90d",
            F.current_timestamp().alias("feature_snapshot_at_utc"),
        )
    )


# COMMAND ----------
customer_360 = build_customer_360(
    spark.table("standardized_crm.customer"),
    spark.table("standardized_commerce.order"),
    spark.table("standardized_subscription.lifecycle_current"),
    spark.table("standardized_product.engagement_daily"),
    spark.table("standardized_support.ticket"),
)

customer_360.createOrReplaceTempView("customer_360_updates")
spark.sql(
    """
    MERGE INTO curated_customer.customer_360 AS target
    USING customer_360_updates AS source
      ON target.customer_id = source.customer_id
    WHEN MATCHED THEN UPDATE SET *
    WHEN NOT MATCHED THEN INSERT *
    """
)

