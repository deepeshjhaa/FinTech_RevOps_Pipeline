USE fintech_revops;

-- order to settlement and revenue leakage funnel
with payment_summary as(
    select order_id, count(*) as total_attempts,
    sum(case when status="SUCCESS" Then 1 else 0 end)as success_txn_count,
    sum(case when status="SUCCESS" Then amount_attempted else 0 end)
    from payments
    group by order_id
),
reconciled_orders as(
    select o.order_id, o.Order_status, o.Order_Amount,
    coalesce(p.total_attempts,0) as total_attempts,
    coalesce(p.success_txn_count,0) as success_txn_count,
    coalesce(p.total_captured_amount, 0) as total_captured_amount,
    s.settlement_id, coalesce(s.gross_amount,0) as settled_gross_amount,
    coalesce(s.mdr_fee, 0)as mdr_fee,
    coalesce(s.net_settled_amount,0) as net_settled_amount
    from orders o 
    left join payment_summary p on o.order_id=p.order_id
    left join settlements s on o.order_id=s.order_id
)
select Order_status, count(order_id) as total_orders, sum(Order_Amount) as gross_order_value,
sum(total_captured_amount) as Captured_payment_value,
count(settlement_id) as settled_order,
sum(settled_gross_amount) as settled_gross_amount,
sum(mdr_fee)as total_mdr_reduction,
SUM(net_settled_amount) AS net_bank_payout,
SUM(Order_Amount) - SUM(net_settled_amount) AS total_leakage_and_fees
FROM reconciled_orders
GROUP BY Order_status
ORDER BY gross_order_value DESC;


-- 3-WAY FINANCIAL RECONCILIATION EXCEPTIONS (ANOMALY DETECTION)
with payment_agg as(
select order_id, sum(case when status="SUCCESS" Then 1 else 0 end) as success_count,
sum(case when status="SUCCESS" then amount_attempted else 0 end) as captured_amount
from payments
group by order_id
),
recon_audit as(
select o.order_id, o.order_date, o.Order_status, o.Order_Amount,
coalesce(p.success_count, 0) as success_count,
coalesce(p.captured_amount,0) as captured_amount,
s.settlement_id, s.gateway as settlement_gateway,
coalesce(s.gross_amount, 0) as settled_gross_amount,
case
	when coalesce(p.success_count,0) >1 then "Duplicate Successful Payment"
	when coalesce(p.success_count,0)=1 and s.settlement_id is null then "Unsettled Capture (Stuck at Gateway)"
	when coalesce(p.success_count, 0)=0 and s.settlement_id is not null then "Orphan Settlement (No Success Txn)"
	when s.settlement_id is not null and abs(o.Order_Amount-s.gross_amount)>0.01 THEN 'Settlement Amount Mismatch'
	WHEN s.settlement_id IS NOT NULL THEN 'Reconciled'
	else "Failed/ unpaid order"
END AS recon_status
from orders o 
left join payment_agg p on o.order_id=p.order_id
left join settlements s on o.order_id=s.order_id
)
select recon_status, count(*) as order_count ,sum(Order_Amount) as total_order_amount,
sum(captured_amount) as total_captured_amount,
sum(settled_gross_amount) as total_settled_amount,
sum(captured_amount)-sum(settled_gross_amount) as net_unrecoiled_gap
from recon_audit
group by recon_status
order by order_count DESC;

-- PAYMENT GATEWAY & METHOD PERFORMANCE + RETRY RECOVERY RATE
With order_payment_journey as (
select order_id, gateway, payment_method, count(*) as attempts_made,
max(case when attempt_no =1 and status="SUCCESS" then 1 else 0 end) as first_try_Successfull,
max(case when attempt_no>1 and status="SUCCESS" then 1 else 0 end) as retry_recovered,
max(case when status ="SUCCESS" then 1 else 0 end) as eventual_success
from payments
group by order_id, gateway, payment_method
)
select
gateway, payment_method, COUNT(DISTINCT order_id) AS total_orders_attempted,
SUM(attempts_made) AS total_txn_attempts, round(sum(first_try_successfull)*100/nullif(COUNT(DISTINCT order_id), 0), 2) AS first_attempt_success_pct,
ROUND(SUM(retry_recovered) * 100.0 / NULLIF(COUNT(DISTINCT order_id) - SUM(first_try_successfull), 0), 2) AS failed_order_recovery_pct,
ROUND(SUM(eventual_success) * 100.0 / NULLIF(COUNT(DISTINCT order_id), 0), 2) AS overall_conversion_pct
from order_payment_journey
group by gateway, payment_method
order by gateway, overall_conversion_pct;

-- TOP PAYMENT FAILURE REASONS BY GATEWAY

WITH failure_counts AS (
    SELECT
        gateway,
        COALESCE(NULLIF(failure_reason, ''), 'Unknown / Unspecified') AS failure_reason,
        COUNT(*) AS failed_attempts,
        SUM(amount_attempted) AS failed_volume
    FROM payments
    WHERE status = 'FAILED'
    GROUP BY gateway, COALESCE(NULLIF(failure_reason, ''), 'Unknown / Unspecified')
),
ranked_failures AS (
    SELECT
        gateway,
        failure_reason,
        failed_attempts,
        failed_volume,
        ROUND(failed_attempts * 100.0 / SUM(failed_attempts) OVER (PARTITION BY gateway), 2) AS share_of_gateway_failures_pct,
        DENSE_RANK() OVER (PARTITION BY gateway ORDER BY failed_attempts DESC) AS failure_rank
    FROM failure_counts
)
SELECT
    gateway,
    failure_rank,
    failure_reason,
    failed_attempts,
    failed_volume,
    share_of_gateway_failures_pct
FROM ranked_failures
WHERE failure_rank <= 3
ORDER BY gateway, failure_rank;

-- GATEWAY SETTLEMENT TURNAROUND TIME (TAT) & EFFECTIVE MDR FEE %-- 
with latest_success_txn as (select order_id, attempt_timestamp, 
row_number() over (partition by order_id order by attempt_timestamp desc) as rn
from payments 
where status="SUCCESS"
)
select s.gateway, count(s.settlement_id) as settled_txn_count,
sum(s.gross_amount) as total_gross_settled,
sum(s.mdr_fee) as total_mdr_paid,
sum(s.net_settled_amount) as total_net_recieved,
round(sum(s.mdr_fee)*100/nullif(sum(s.gross_amount),0),2) as effective_mdr_pct,
round(avg(Datediff(s.settlement_date, date(p.attempt_timestamp))),2) as avg_settlement_tat_days,
max(datediff(s.settlement_date, date(p.attempt_timestamp))) as max_settlement_tat_days
from settlements s inner join latest_success_txn p
on s.order_id=p.order_id
and p.rn=1
group by s.gateway
order by total_net_recieved desc;
-- MONTHLY REVENUE TREND, MoM GROWTH (LAG), & CUMULATIVE NET REVENUE
WITH monthly_metrics AS (
    SELECT
        DATE_FORMAT(o.order_date, '%Y-%m') AS order_month,
        COUNT(DISTINCT o.order_id) AS total_orders,
        SUM(o.Order_Amount) AS gross_order_revenue,
        COALESCE(SUM(s.net_settled_amount), 0) AS net_settled_revenue
    FROM orders o
    LEFT JOIN settlements s ON o.order_id = s.order_id
    GROUP BY DATE_FORMAT(o.order_date, '%Y-%m')
)
SELECT
    order_month,
    total_orders,
    gross_order_revenue,
    net_settled_revenue,
    LAG(net_settled_revenue) OVER (ORDER BY order_month) AS prev_month_net_revenue,
    ROUND(
        (net_settled_revenue - LAG(net_settled_revenue) OVER (ORDER BY order_month)) * 100.0 /
        NULLIF(LAG(net_settled_revenue) OVER (ORDER BY order_month), 0),
        2
    ) AS mom_net_growth_pct,
    SUM(net_settled_revenue) OVER (ORDER BY order_month) AS cumulative_net_revenue
FROM monthly_metrics
ORDER BY order_month;

-- ACQUISITION CHANNEL LTV & REPEAT PURCHASE VELOCITY 
WITH settled_customer_orders AS (
    SELECT
        c.acquisition_channel,
        c.customer_id,
        o.order_id,
        o.order_date,
        s.net_settled_amount,
        ROW_NUMBER() OVER (PARTITION BY c.customer_id ORDER BY o.order_date, o.order_id) AS order_seq,
        DATEDIFF(
            o.order_date,
            LAG(o.order_date) OVER (PARTITION BY c.customer_id ORDER BY o.order_date, o.order_id)
        ) AS days_since_prev_order
    FROM customers c
    INNER JOIN orders o ON c.customer_id = o.customer_id
    INNER JOIN settlements s ON o.order_id = s.order_id
)
SELECT
    acquisition_channel,
    COUNT(DISTINCT customer_id) AS active_paying_customers,
    COUNT(order_id) AS total_settled_orders,
    ROUND(COUNT(order_id) * 1.0 / NULLIF(COUNT(DISTINCT customer_id), 0), 2) AS avg_orders_per_customer,
    ROUND(SUM(net_settled_amount) / NULLIF(COUNT(DISTINCT customer_id), 0), 2) AS avg_customer_net_ltv,
    ROUND(AVG(CASE WHEN order_seq = 2 THEN days_since_prev_order END), 1) AS avg_days_to_second_order
FROM settled_customer_orders
GROUP BY acquisition_channel
ORDER BY avg_customer_net_ltv DESC;
