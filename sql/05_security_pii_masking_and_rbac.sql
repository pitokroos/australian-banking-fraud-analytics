-- =============================================================================
-- 05_security_pii_masking_and_rbac.sql
-- Goal 2 (SFIA 9: SCTY) — Least-Privilege PII-Masked Analytical Views
-- Target Engine: DuckDB (data/warehouse.duckdb)
-- Alignment: Australian Privacy Act 1988 (APP 11), APRA CPS 234, ACSC Access Control
-- =============================================================================

-- 1. Masked Customer Dimension for General BI Analysts
-- Replaces raw customer_id with a deterministic 12-char SHA-256 pseudonym
-- and suppresses city-level granularity to reduce re-identification risk.
CREATE OR REPLACE VIEW vw_analyst_customers_masked AS
SELECT
    'TOK_' || SUBSTRING(sha256(customer_id), 1, 12) AS customer_token,
    age_group,
    state,
    customer_segment,
    kyc_status,
    risk_profile
FROM dim_customer;

-- 2. Masked Account Dimension for General BI Analysts
-- Redacts account_id and BSB branch suffixes and bands opening balances
-- so dashboard analysts cannot inspect individual customer wealth or BSBs.
CREATE OR REPLACE VIEW vw_analyst_accounts_masked AS
SELECT
    SUBSTRING(account_id, 1, 4) || '****' || RIGHT(account_id, 2) AS masked_account_id,
    'TOK_' || SUBSTRING(sha256(customer_id), 1, 12) AS customer_token,
    SUBSTRING(bsb_number, 1, 3) || '*-***' AS masked_bsb,
    account_type,
    EXTRACT(YEAR FROM open_date) AS open_year,
    CASE
        WHEN opening_balance_aud < 5000 THEN '<$5K'
        WHEN opening_balance_aud < 20000 THEN '$5K-$20K'
        WHEN opening_balance_aud < 50000 THEN '$20K-$50K'
        ELSE '$50K+'
    END AS opening_balance_band
FROM dim_account;

-- 3. Redacted Operational Fraud Alerts View (Joined to State/Segment Only)
-- Allows BI reporting and SLA monitoring without exposing raw customer/account IDs.
CREATE OR REPLACE VIEW vw_analyst_alerts_redacted AS
SELECT
    fa.alert_id,
    fa.transaction_id,
    SUBSTRING(fa.account_id, 1, 4) || '****' || RIGHT(fa.account_id, 2) AS masked_account_id,
    'TOK_' || SUBSTRING(sha256(fa.customer_id), 1, 12) AS customer_token,
    c.state,
    c.customer_segment,
    fa.alert_time,
    fa.amount,
    fa.channel,
    fa.risk_score,
    fa.risk_tier,
    fa.triggered_rules,
    fa.rule_count,
    fa.investigation_status,
    fa.assigned_queue,
    fa.sla_target_minutes,
    fa.actual_handling_minutes,
    fa.sla_breach_flag,
    fa.is_confirmed_fraud
FROM fact_fraud_alerts fa
INNER JOIN dim_customer c
    ON fa.customer_id = c.customer_id;
