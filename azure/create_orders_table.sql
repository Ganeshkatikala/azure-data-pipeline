-- Azure SQL Database schema for the pipeline's `orders` table.
-- Documented procedure only: this project has NOT been deployed to Azure.
-- Run this once against your Azure SQL database (e.g. in the Azure portal
-- Query editor, Azure Data Studio, or sqlcmd) before the first load.
-- It mirrors the local SQLite schema in etl_pipeline/load.py.

IF OBJECT_ID(N'dbo.orders', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.orders (
        order_id      NVARCHAR(50)   NOT NULL PRIMARY KEY,
        order_date    DATE           NOT NULL,
        customer_id   NVARCHAR(50)   NOT NULL,
        customer_name NVARCHAR(200)  NULL,
        product       NVARCHAR(200)  NOT NULL,
        category      NVARCHAR(100)  NULL,
        quantity      INT            NOT NULL,
        unit_price    DECIMAL(10, 2) NOT NULL,
        total_amount  DECIMAL(12, 2) NOT NULL,
        region        NVARCHAR(100)  NULL,
        status        NVARCHAR(30)   NOT NULL,
        CONSTRAINT CK_orders_quantity_positive CHECK (quantity > 0),
        CONSTRAINT CK_orders_unit_price_non_negative CHECK (unit_price >= 0),
        CONSTRAINT CK_orders_status CHECK (
            status IN ('completed', 'pending', 'cancelled', 'refunded')
        )
    );
END;
