-- =============================================================================
-- 02_data_quality_audit.sql
-- Automated Star Schema Row-Count & 5-Way Referential Integrity Gate
-- =============================================================================

-- 1. Table Row Count Summary
SELECT '1. dim_date' AS table_name, COUNT(*) AS row_count FROM dim_date
UNION ALL SELECT '2. dim_customer', COUNT(*) FROM dim_customer
UNION ALL SELECT '3. dim_account', COUNT(*) FROM dim_account
UNION ALL SELECT '4. dim_device', COUNT(*) FROM dim_device
UNION ALL SELECT '5. dim_merchant', COUNT(*) FROM dim_merchant
UNION ALL SELECT '6. fact_transactions', COUNT(*) FROM fact_transactions
UNION ALL SELECT '7. fact_fraud_alerts', COUNT(*) FROM fact_fraud_alerts
ORDER BY table_name;

-- 2. 5-Way Star Schema Foreign Key Integrity & Volume Audit
SELECT 
    SUM(CASE WHEN a.account_id IS NULL THEN 1 ELSE 0 END) AS orphan_accounts,
    SUM(CASE WHEN c.customer_id IS NULL THEN 1 ELSE 0 END) AS orphan_customers,
    SUM(CASE WHEN d.device_id IS NULL THEN 1 ELSE 0 END) AS orphan_devices,
    SUM(CASE WHEN m.merchant_id IS NULL THEN 1 ELSE 0 END) AS orphan_merchants,
    SUM(CASE WHEN dt.date_key IS NULL THEN 1 ELSE 0 END) AS orphan_dates,
    COUNT(*) AS total_transactions,
    ROUND(SUM(t.amount), 2) AS total_volume_aud,
    SUM(t.is_fraud_actual) AS total_ground_truth_fraud_tx,
    ROUND(SUM(CASE WHEN t.is_fraud_actual = 1 THEN t.amount ELSE 0 END), 2) AS total_fraud_exposure_aud
FROM fact_transactions t
LEFT JOIN dim_account a ON t.account_id = a.account_id
LEFT JOIN dim_customer c ON a.customer_id = c.customer_id
LEFT JOIN dim_device d ON t.device_id = d.device_id
LEFT JOIN dim_merchant m ON t.merchant_id = m.merchant_id
LEFT JOIN dim_date dt ON t.date_key = dt.date_key;
