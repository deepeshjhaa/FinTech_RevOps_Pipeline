USE fintech_revops;

-- VIEW 1: MASTER ORDER-TO-SETTLEMENT RECONCILIATION
CREATE OR REPLACE VIEW vw_revops_master_reconciliation AS
WITH payment_agg AS (
    SELECT
        order_id,COUNT(*) AS total_attempts,
        SUM(CASE WHEN status = 'SUCCESS' THEN 1 ELSE 0 END) AS success_count,
        SUM(CASE WHEN status = 'SUCCESS' THEN amount_attempted ELSE 0 END) AS captured_amount,
        COALESCE(MAX(CASE WHEN status = 'SUCCESS' THEN gateway END),MAX(gateway)) AS payment_gateway,
        COALESCE(
            MAX(CASE WHEN status = 'SUCCESS' THEN payment_method END),
            MAX(payment_method)
        ) AS payment_method,
        MAX(CASE WHEN status = 'SUCCESS' THEN DATE(attempt_timestamp) END) AS success_date
    FROM payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.customer_id,
    c.acquisition_channel,
    o.order_date,
    DATE_FORMAT(o.order_date, '%Y-%m') AS order_month,
    o.Order_status,
    o.Order_Amount AS gross_order_amount,
    COALESCE(p.total_attempts, 0) AS total_attempts,
    COALESCE(p.success_count, 0) AS success_count,
    COALESCE(p.captured_amount, 0) AS captured_amount,
    COALESCE(p.payment_gateway, 'Unattempted') AS payment_gateway,
    COALESCE(p.payment_method, 'Unattempted') AS payment_method,
    s.settlement_id,
    s.settlement_date,
    COALESCE(s.gross_amount, 0) AS settled_gross_amount,
    COALESCE(s.mdr_fee, 0) AS mdr_fee,
    COALESCE(s.net_settled_amount, 0) AS net_settled_amount,
    CASE
        WHEN s.settlement_date IS NOT NULL AND p.success_date IS NOT NULL
        THEN DATEDIFF(s.settlement_date, p.success_date)
        ELSE NULL
    END AS settlement_tat_days,
    CASE
        WHEN COALESCE(p.success_count, 0) > 1 THEN 'Duplicate Successful Payment'
        WHEN COALESCE(p.success_count, 0) = 1 AND s.settlement_id IS NULL THEN 'Unsettled Capture (Stuck at Gateway)'
        WHEN COALESCE(p.success_count, 0) = 0 AND s.settlement_id IS NOT NULL THEN 'Orphan Settlement (No Success Txn)'
        WHEN s.settlement_id IS NOT NULL AND ABS(o.Order_Amount - s.gross_amount) > 0.01 THEN 'Settlement Amount Mismatch'
        WHEN s.settlement_id IS NOT NULL THEN 'Reconciled'
        ELSE 'Failed / Unpaid Order'
    END AS recon_status
FROM orders o
LEFT JOIN customers c ON o.customer_id = c.customer_id
LEFT JOIN payment_agg p ON o.order_id = p.order_id
LEFT JOIN settlements s ON o.order_id = s.order_id;



-- VIEW 2: GATEWAY & PAYMENT METHOD CONVERSION + RETRY RECOVERY
CREATE OR REPLACE VIEW vw_gateway_payment_performance AS
WITH order_payment_journey AS (
    SELECT
        order_id,
        gateway,
        payment_method,
        COUNT(*) AS attempts_made,
        MAX(CASE WHEN attempt_no = 1 AND status = 'SUCCESS' THEN 1 ELSE 0 END) AS first_try_success,
        MAX(CASE WHEN attempt_no > 1 AND status = 'SUCCESS' THEN 1 ELSE 0 END) AS retry_recovered,
        MAX(CASE WHEN status = 'SUCCESS' THEN 1 ELSE 0 END) AS eventual_success
    FROM payments
    GROUP BY order_id, gateway, payment_method
)
SELECT
    gateway,
    payment_method,
    COUNT(DISTINCT order_id) AS total_orders_attempted,
    SUM(attempts_made) AS total_txn_attempts,
    SUM(first_try_success) AS first_try_orders,
    SUM(retry_recovered) AS retry_recovered_orders,
    SUM(eventual_success) AS total_converted_orders,
    ROUND(SUM(first_try_success) * 100.0 / NULLIF(COUNT(DISTINCT order_id), 0), 2) AS first_attempt_success_pct,
    ROUND(SUM(retry_recovered) * 100.0 / NULLIF(COUNT(DISTINCT order_id) - SUM(first_try_success), 0), 2) AS failed_order_recovery_pct,
    ROUND(SUM(eventual_success) * 100.0 / NULLIF(COUNT(DISTINCT order_id), 0), 2) AS overall_conversion_pct
FROM order_payment_journey
GROUP BY gateway, payment_method;


-- VIEW 3: PAYMENT FAILURE REASONS BREAKDOWN BY GATEWAY
CREATE OR REPLACE VIEW vw_gateway_failure_reasons AS
SELECT
    gateway,
    payment_method,
    COALESCE(NULLIF(failure_reason, ''), 'Unknown / Unspecified') AS failure_reason,
    COUNT(*) AS failed_attempts,
    SUM(amount_attempted) AS failed_volume
FROM payments
WHERE status = 'FAILED'
GROUP BY
    gateway,
    payment_method,
    COALESCE(NULLIF(failure_reason, ''), 'Unknown / Unspecified');
    
    
    UPDATE orders
SET order_date = STR_TO_DATE(
    CONCAT('2026-', LPAD(MONTH(order_date), 2, '0'), '-', LPAD(MOD(YEAR(order_date), 100), 2, '0')),
    '%Y-%m-%d'
)
WHERE YEAR(order_date) <> 2026
  AND DAY(order_date) = 26;
  
  UPDATE settlements
SET settlement_date = STR_TO_DATE(
    CONCAT('2026-', LPAD(MONTH(settlement_date), 2, '0'), '-', LPAD(MOD(YEAR(settlement_date), 100), 2, '0')),
    '%Y-%m-%d'
)
WHERE YEAR(settlement_date) <> 2026
  AND DAY(settlement_date) = 26;
  
  
SELECT DATE_FORMAT(order_date, '%Y-%m') AS order_month, COUNT(*) AS orders
FROM orders
GROUP BY order_month
ORDER BY order_month;