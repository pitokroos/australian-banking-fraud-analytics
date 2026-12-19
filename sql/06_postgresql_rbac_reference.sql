-- =============================================================================
-- 06_postgresql_rbac_reference.sql
-- Goal 2 (SFIA 9: SCTY) — Enterprise Least-Privilege RBAC Reference Blueprint
-- Target Engine: PostgreSQL 15+ (Enterprise Deployment Equivalent of DuckDB Views)
-- Alignment: ACSC Information Security Manual (Access Control) & APRA CPS 234
-- =============================================================================

-- 1. Create Segregated Functional Roles (No Login on Group Roles)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'fraud_bi_analyst') THEN
        CREATE ROLE fraud_bi_analyst NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aml_investigator') THEN
        CREATE ROLE aml_investigator NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'data_engineer_etl') THEN
        CREATE ROLE data_engineer_etl NOLOGIN;
    END IF;
END
$$;

-- 2. Default-Deny Baseline: Revoke Implicit Public Privileges
REVOKE ALL ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC;

-- 3. Least-Privilege Grants for General BI Analysts (Masked Views Only)
GRANT USAGE ON SCHEMA public TO fraud_bi_analyst;
GRANT SELECT ON
    vw_analyst_customers_masked,
    vw_analyst_accounts_masked,
    vw_analyst_alerts_redacted
TO fraud_bi_analyst;
-- Explicitly ensure base PII/account tables remain inaccessible to BI analysts:
REVOKE SELECT ON dim_customer, dim_account, fact_fraud_alerts FROM fraud_bi_analyst;

-- 4. Authorised AML/CTF Investigators (AUSTRAC SMR Access — Read-Only on Base Tables)
GRANT USAGE ON SCHEMA public TO aml_investigator;
GRANT SELECT ON
    dim_customer,
    dim_account,
    dim_device,
    dim_merchant,
    dim_date,
    fact_transactions,
    fact_fraud_alerts
TO aml_investigator;

-- 5. Automated ETL Service Account (Scoped Write Privileges Without Superuser)
GRANT USAGE ON SCHEMA public TO data_engineer_etl;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO data_engineer_etl;
