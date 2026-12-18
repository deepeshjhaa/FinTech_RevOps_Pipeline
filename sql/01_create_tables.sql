CREATE DATABASE IF NOT EXISTS fintech_revops;
use fintech_revops;

DROP TABLE IF EXISTS settlements;
DROP TABLE IF EXISTS payments;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS customers;

-- Table creation
-- Customer_table
CREATE Table customers(
    customer_id Varchar(50) PRIMARY key,
    customer_name Varchar(100),
    Email_id Varchar(150),
    City Varchar(100),
    acquisition_channel Varchar(50),
    signup_date DATE
);

-- Order
CREATE Table orders(
    order_id Varchar(50) PRIMARY key,
    customer_id Varchar(50),
    order_date Date,
    Product_category Varchar(100),
    Order_Amount Decimal(12,2),
    Order_status Varchar(50),
    INDEX idx_orders_customer(customer_id),
    INDEX idx_orders_date (order_date)
);

-- Payment
CREATE Table payments(
    txn_id Varchar(50) PRIMARY KEY,
    order_id Varchar(50),
    attempt_no INT,
    gateway Varchar(50),
    payment_method Varchar(50),
    amount_attempted DECIMAL(12, 2),
    status VARCHAR(50),
    failure_reason VARCHAR(255),
    attempt_timestamp DATETIME,
    INDEX idx_payments_order (order_id),
    INDEX idx_payments_status (status)
);

-- Settlements
CREATE Table settlements(
    settlement_id VARCHAR(50) PRIMARY KEY,
    order_id VARCHAR(50),
    gateway VARCHAR(50),
    gross_amount DECIMAL(12, 2),
    mdr_fee DECIMAL(12, 2),
    net_settled_amount DECIMAL(12, 2),
    settlement_date DATE,
    UTR_number VARCHAR(100),
    INDEX idx_settlements_order (order_id)
)