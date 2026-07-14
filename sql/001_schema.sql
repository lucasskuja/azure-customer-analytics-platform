IF
    NOT EXISTS (
        SELECT 1 FROM sys.schemas
        WHERE name = N'customer_analytics'
    )
    BEGIN
        EXEC (N'CREATE SCHEMA customer_analytics AUTHORIZATION dbo');
    END;
GO

IF OBJECT_ID(N'customer_analytics.customer_360_stage', N'U') IS NULL
    BEGIN
        CREATE TABLE customer_analytics.customer_360_stage (
            customer_id VARCHAR(64) NOT NULL,
            country_code CHAR(2) NULL,
            customer_status VARCHAR(20) NOT NULL,
            consent_marketing BIT NOT NULL,
            first_order_at_utc DATETIME2(3) NULL,
            last_order_at_utc DATETIME2(3) NULL,
            lifetime_orders BIGINT NOT NULL,
            lifetime_net_revenue DECIMAL(19, 4) NOT NULL,
            subscription_status VARCHAR(30) NULL,
            plan_code VARCHAR(50) NULL,
            renewal_at_utc DATETIME2(3) NULL,
            sessions_30d BIGINT NOT NULL,
            last_activity_date DATE NULL,
            support_tickets_90d BIGINT NOT NULL,
            avg_resolution_hours_90d DECIMAL(12, 2) NULL,
            feature_snapshot_at_utc DATETIME2(3) NOT NULL,
            source_run_id VARCHAR(64) NOT NULL,
            CONSTRAINT pk_customer_360_stage PRIMARY KEY CLUSTERED (customer_id)
        );
    END;
GO
