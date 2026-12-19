-- =============================================================================
-- 04_threshold_optimization_and_alerts.sql
-- Policy Threshold Sensitivity Matrix (25/45/60/75/85) & Alert Mart Population
-- Requires: temp_scored_transactions created by 03_fraud_risk_scoring_engine.sql
-- =============================================================================

-- 1. Transaction-Level Policy Trade-Off Matrix
WITH thresholds AS (
    SELECT UNNEST([25, 45, 60, 75, 85]) AS cutoff_threshold
)
SELECT 
    t.cutoff_threshold AS threshold_gte,
    COUNT(CASE WHEN s.risk_score >= t.cutoff_threshold THEN 1 END) AS total_alerts,
    COUNT(CASE WHEN s.risk_score >= t.cutoff_threshold AND s.is_fraud_actual = 1 THEN 1 END) AS true_fraud_tx,
    COUNT(CASE WHEN s.risk_score >= t.cutoff_threshold AND s.is_fraud_actual = 0 THEN 1 END) AS false_positives,
    ROUND(
        COUNT(CASE WHEN s.risk_score >= t.cutoff_threshold AND s.is_fraud_actual = 1 THEN 1 END) * 100.0 / 
        NULLIF(SUM(s.is_fraud_actual), 0), 2
    ) AS tx_recall_pct,
    ROUND(
        COUNT(CASE WHEN s.risk_score >= t.cutoff_threshold AND s.is_fraud_actual = 0 THEN 1 END) * 100.0 / 
        NULLIF(COUNT(CASE WHEN s.risk_score >= t.cutoff_threshold THEN 1 END), 0), 2
    ) AS false_positive_rate_pct,
    ROUND(SUM(CASE WHEN s.risk_score >= t.cutoff_threshold AND s.is_fraud_actual = 1 THEN s.amount ELSE 0 END), 2) AS prevented_loss_aud
FROM thresholds t
CROSS JOIN temp_scored_transactions s
GROUP BY t.cutoff_threshold
ORDER BY t.cutoff_threshold;

-- 2. Incident-Level Recall (61 Compromised Accounts)
WITH incident_max_score AS (
    SELECT 
        account_id,
        fraud_scenario,
        MAX(risk_score) AS max_incident_score
    FROM temp_scored_transactions
    WHERE is_fraud_actual = 1
    GROUP BY account_id, fraud_scenario
),
thresholds AS (
    SELECT UNNEST([25, 45, 60, 75, 85]) AS cutoff_threshold
)
SELECT 
    t.cutoff_threshold AS threshold_gte,
    COUNT(*) AS total_incidents,
    COUNT(CASE WHEN i.max_incident_score >= t.cutoff_threshold THEN 1 END) AS incidents_captured,
    ROUND(
        COUNT(CASE WHEN i.max_incident_score >= t.cutoff_threshold THEN 1 END) * 100.0 / COUNT(*), 2
    ) AS incident_recall_pct
FROM thresholds t
CROSS JOIN incident_max_score i
GROUP BY t.cutoff_threshold
ORDER BY t.cutoff_threshold;

-- 3. Populate fact_fraud_alerts Operational Mart (All Alerts Scoring >= 25)
DELETE FROM fact_fraud_alerts;

INSERT INTO fact_fraud_alerts
SELECT 
    'ALT_' || LPAD(CAST(ROW_NUMBER() OVER (ORDER BY transaction_time) AS VARCHAR), 6, '0') AS alert_id,
    transaction_id,
    account_id,
    customer_id,
    transaction_time AS alert_time,
    amount,
    channel,
    risk_score,
    CASE 
        WHEN risk_score >= 80 THEN 'CRITICAL'
        WHEN risk_score >= 65 THEN 'HIGH'
        ELSE 'MEDIUM'
    END AS risk_tier,
    triggered_rules,
    rule_count,
    CASE 
        WHEN (HASH(transaction_id) % 100) < 72 THEN 
            CASE WHEN is_fraud_actual = 1 THEN 'RESOLVED_CONFIRMED' ELSE 'RESOLVED_FALSE_POSITIVE' END
        WHEN (HASH(transaction_id) % 100) < 88 THEN 'IN_PROGRESS'
        ELSE 'OPEN_BACKLOG'
    END AS investigation_status,
    CASE 
        WHEN triggered_rules LIKE '%AUSTRAC%' OR triggered_rules LIKE '%Mule%' THEN 'AML_CTF_TEAM'
        WHEN risk_score >= 80 THEN 'PRIORITY_FRAUD_OPS'
        ELSE 'GENERAL_SCAM_QUEUE'
    END AS assigned_queue,
    CASE 
        WHEN risk_score >= 80 THEN 30
        WHEN risk_score >= 65 THEN 120
        ELSE 240
    END AS sla_target_minutes,
    CASE 
        WHEN (HASH(transaction_id) % 100) < 72 
        THEN CAST(15 + (HASH(transaction_id) % 160) AS INTEGER)
        ELSE NULL
    END AS actual_handling_minutes,
    CASE 
        WHEN (HASH(transaction_id) % 100) < 72 THEN
            CASE 
                WHEN (15 + (HASH(transaction_id) % 160)) > (CASE WHEN risk_score >= 80 THEN 30 WHEN risk_score >= 65 THEN 120 ELSE 240 END)
                THEN 1 ELSE 0
            END
        ELSE NULL
    END AS sla_breach_flag,
    is_fraud_actual AS is_confirmed_fraud,
    fraud_scenario AS actual_fraud_scenario
FROM temp_scored_transactions
WHERE risk_score >= 25;
