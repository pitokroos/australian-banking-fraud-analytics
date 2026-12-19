-- =============================================================================
-- 01_star_schema_ddl.sql
-- Australian Banking Fraud Analytics Platform — Star Schema DDL & Ingestion
-- Target Engine: DuckDB (data/warehouse.duckdb)
-- =============================================================================

DROP TABLE IF EXISTS fact_fraud_alerts;
DROP TABLE IF EXISTS fact_transactions;
DROP TABLE IF EXISTS dim_account;
DROP TABLE IF EXISTS dim_customer;
DROP TABLE IF EXISTS dim_device;
DROP TABLE IF EXISTS dim_merchant;
DROP TABLE IF EXISTS dim_date;

-- 1. dim_date (92 calendar days: Q3 2026)
CREATE TABLE dim_date (
    date_key INTEGER PRIMARY KEY,
    full_date DATE NOT NULL,
    day_of_week INTEGER NOT NULL,
    day_name VARCHAR NOT NULL,
    is_weekend INTEGER NOT NULL,
    month_num INTEGER NOT NULL,
    month_name VARCHAR NOT NULL,
    quarter VARCHAR NOT NULL,
    year INTEGER NOT NULL
);

INSERT INTO dim_date
SELECT 
    CAST(date_key AS INTEGER),
    CAST(full_date AS DATE),
    CAST(day_of_week AS INTEGER),
    CAST(day_name AS VARCHAR),
    CAST(is_weekend AS INTEGER),
    CAST(month_num AS INTEGER),
    CAST(month_name AS VARCHAR),
    CAST(quarter AS VARCHAR),
    CAST(year AS INTEGER)
FROM read_csv_auto('data/raw/dim_date.csv');

-- 2. dim_customer (1,000 Australian banking customers across 5 states & 3 segments)
CREATE TABLE dim_customer (
    customer_id VARCHAR PRIMARY KEY,
    age_group VARCHAR NOT NULL,
    state VARCHAR NOT NULL,
    home_city VARCHAR NOT NULL,
    customer_segment VARCHAR NOT NULL,
    kyc_status VARCHAR NOT NULL,
    risk_profile VARCHAR NOT NULL
);

INSERT INTO dim_customer
SELECT 
    CAST(customer_id AS VARCHAR),
    CAST(age_group AS VARCHAR),
    CAST(state AS VARCHAR),
    CAST(home_city AS VARCHAR),
    CAST(customer_segment AS VARCHAR),
    CAST(kyc_status AS VARCHAR),
    CAST(risk_profile AS VARCHAR)
FROM read_csv_auto('data/raw/dim_customer.csv');

-- 3. dim_account (1,000 NAB BSB 08x-xxx accounts)
CREATE TABLE dim_account (
    account_id VARCHAR PRIMARY KEY,
    customer_id VARCHAR NOT NULL,
    bsb_number VARCHAR NOT NULL,
    account_type VARCHAR NOT NULL,
    open_date DATE NOT NULL,
    opening_balance_aud DECIMAL(15,2) NOT NULL
);

INSERT INTO dim_account
SELECT 
    CAST(account_id AS VARCHAR),
    CAST(customer_id AS VARCHAR),
    CAST(bsb_number AS VARCHAR),
    CAST(account_type AS VARCHAR),
    CAST(open_date AS DATE),
    CAST(opening_balance_aud AS DECIMAL(15,2))
FROM read_csv_auto('data/raw/dim_account.csv');

-- 4. dim_device (1,000 trusted customer devices + 50 untrusted threat devices)
CREATE TABLE dim_device (
    device_id VARCHAR PRIMARY KEY,
    device_type VARCHAR NOT NULL,
    is_trusted_device INTEGER NOT NULL,
    security_posture VARCHAR NOT NULL
);

INSERT INTO dim_device
SELECT 
    CAST(device_id AS VARCHAR),
    CAST(device_type AS VARCHAR),
    CAST(is_trusted_device AS INTEGER),
    CAST(security_posture AS VARCHAR)
FROM read_csv_auto('data/raw/dim_device.csv');

-- 5. dim_merchant (15 merchants across LOW, MEDIUM, and HIGH risk categories)
CREATE TABLE dim_merchant (
    merchant_id VARCHAR PRIMARY KEY,
    merchant_name VARCHAR NOT NULL,
    category VARCHAR NOT NULL,
    risk_level VARCHAR NOT NULL,
    country_code VARCHAR NOT NULL
);

INSERT INTO dim_merchant
SELECT 
    CAST(merchant_id AS VARCHAR),
    CAST(merchant_name AS VARCHAR),
    CAST(category AS VARCHAR),
    CAST(risk_level AS VARCHAR),
    CAST(country_code AS VARCHAR)
FROM read_csv_auto('data/raw/dim_merchant.csv');

-- 6. fact_transactions (62,499 transactions physically ordered by account_id, transaction_time)
CREATE TABLE fact_transactions (
    transaction_id VARCHAR PRIMARY KEY,
    account_id VARCHAR NOT NULL,
    date_key INTEGER NOT NULL,
    transaction_time TIMESTAMP NOT NULL,
    direction VARCHAR NOT NULL,
    amount DECIMAL(15,2) NOT NULL,
    channel VARCHAR NOT NULL,
    device_id VARCHAR NOT NULL,
    merchant_id VARCHAR NOT NULL,
    location_city VARCHAR NOT NULL,
    is_fraud_actual INTEGER NOT NULL,
    fraud_scenario VARCHAR NOT NULL
);

INSERT INTO fact_transactions
SELECT 
    CAST(transaction_id AS VARCHAR),
    CAST(account_id AS VARCHAR),
    CAST(date_key AS INTEGER),
    CAST(transaction_time AS TIMESTAMP),
    CAST(direction AS VARCHAR),
    CAST(amount AS DECIMAL(15,2)),
    CAST(channel AS VARCHAR),
    CAST(device_id AS VARCHAR),
    CAST(merchant_id AS VARCHAR),
    CAST(location_city AS VARCHAR),
    CAST(is_fraud_actual AS INTEGER),
    CAST(fraud_scenario AS VARCHAR)
FROM read_csv_auto('data/raw/fact_transactions.csv')
ORDER BY account_id, transaction_time;

CREATE INDEX idx_fact_tx_acc_time ON fact_transactions(account_id, transaction_time);
CREATE INDEX idx_fact_tx_date ON fact_transactions(date_key);

-- 7. fact_fraud_alerts (Target operational mart populated by Stage 3/4 scoring engine)
CREATE TABLE fact_fraud_alerts (
    alert_id VARCHAR PRIMARY KEY,
    transaction_id VARCHAR NOT NULL,
    account_id VARCHAR NOT NULL,
    customer_id VARCHAR NOT NULL,
    alert_time TIMESTAMP NOT NULL,
    amount DECIMAL(15,2) NOT NULL,
    channel VARCHAR NOT NULL,
    risk_score INTEGER NOT NULL,
    risk_tier VARCHAR NOT NULL,
    triggered_rules VARCHAR NOT NULL,
    rule_count INTEGER NOT NULL,
    investigation_status VARCHAR NOT NULL,
    assigned_queue VARCHAR NOT NULL,
    sla_target_minutes INTEGER NOT NULL,
    actual_handling_minutes INTEGER,
    sla_breach_flag INTEGER,
    is_confirmed_fraud INTEGER NOT NULL,
    actual_fraud_scenario VARCHAR NOT NULL
);
