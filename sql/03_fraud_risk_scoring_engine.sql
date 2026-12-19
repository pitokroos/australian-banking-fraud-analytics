CREATE OR REPLACE TEMP TABLE temp_scored_transactions AS
    WITH cte_enriched_tx AS (
        -- TẦNG 1: Kết nối Star Schema lấy toàn bộ ngữ cảnh Khách hàng, Thiết bị, Merchant
        SELECT 
            t.transaction_id,
            t.account_id,
            a.customer_id,
            t.date_key,
            t.transaction_time,
            t.direction,
            t.amount,
            t.channel,
            t.device_id,
            t.merchant_id,
            t.location_city,
            t.is_fraud_actual,
            t.fraud_scenario,
            c.home_city,
            c.customer_segment,
            c.risk_profile AS customer_risk_profile,
            d.is_trusted_device,
            m.category AS merchant_category,
            m.risk_level AS merchant_risk_level
        FROM fact_transactions t
        INNER JOIN dim_account a ON t.account_id = a.account_id
        INNER JOIN dim_customer c ON a.customer_id = c.customer_id
        INNER JOIN dim_device d ON t.device_id = d.device_id
        INNER JOIN dim_merchant m ON t.merchant_id = m.merchant_id
    ),

    cte_behavioral_windows AS (
        -- TẦNG 2: Ứng dụng SQL Window Functions (ROWS, RANGE, LAG) tạo đặc trưng hành vi
        SELECT 
            e.*,
            -- 2.1. Baseline 30 giao dịch liền trước (Cô lập CURRENT ROW để chống Data Leakage)
            AVG(e.amount) OVER (
                PARTITION BY e.account_id 
                ORDER BY e.transaction_time 
                ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING
            ) AS rolling_avg_30tx,
            
            STDDEV_SAMP(e.amount) OVER (
                PARTITION BY e.account_id 
                ORDER BY e.transaction_time 
                ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING
            ) AS rolling_std_30tx,

            -- 2.2. Velocity Check: Đếm số giao dịch trong cửa sổ 10 phút thực tế
            COUNT(e.transaction_id) OVER (
                PARTITION BY e.account_id 
                ORDER BY e.transaction_time 
                RANGE BETWEEN INTERVAL '10 MINUTE' PRECEDING AND CURRENT ROW
            ) AS tx_count_10m,

            -- 2.3. Structuring / Smurfing Check: Đếm và cộng tiền ATM trong 24 giờ
            COUNT(CASE WHEN e.channel = 'ATM' AND e.direction = 'INBOUND' AND e.amount BETWEEN 2000 AND 9999 THEN 1 END) OVER (
                PARTITION BY e.account_id 
                ORDER BY e.transaction_time 
                RANGE BETWEEN INTERVAL '24 HOUR' PRECEDING AND CURRENT ROW
            ) AS atm_structuring_count_24h,

            SUM(CASE WHEN e.channel = 'ATM' AND e.direction = 'INBOUND' AND e.amount BETWEEN 2000 AND 9999 THEN e.amount ELSE 0 END) OVER (
                PARTITION BY e.account_id 
                ORDER BY e.transaction_time 
                RANGE BETWEEN INTERVAL '24 HOUR' PRECEDING AND CURRENT ROW
            ) AS atm_structuring_sum_24h,

            -- 2.4. Theo dõi dòng tiền luân chuyển nhanh (LAG Functions)
            LAG(e.direction) OVER (
                PARTITION BY e.account_id 
                ORDER BY e.transaction_time
            ) AS prev_direction,

            LAG(e.amount) OVER (
                PARTITION BY e.account_id 
                ORDER BY e.transaction_time
            ) AS prev_amount,

            LAG(e.transaction_time) OVER (
                PARTITION BY e.account_id 
                ORDER BY e.transaction_time
            ) AS prev_tx_time
        FROM cte_enriched_tx e
    ),

    cte_rule_flags AS (
        -- TẦNG 3: Đánh cờ từng tín hiệu gian lận (Fraud Signals Evaluation)
        SELECT 
            w.*,
            -- Tính Z-score an toàn (Tránh lỗi chia cho 0)
            CASE 
                WHEN w.rolling_std_30tx > 0 THEN ROUND((w.amount - w.rolling_avg_30tx) / w.rolling_std_30tx, 2)
                ELSE 0.0 
            END AS amount_z_score,

            -- R01: Amount Anomaly (Z-Score > 3.5 và số tiền >= 1,500 AUD) -> +25 điểm
            CASE 
                WHEN w.rolling_std_30tx > 0 
                     AND ((w.amount - w.rolling_avg_30tx) / w.rolling_std_30tx) > 3.5 
                     AND w.amount >= 1500 THEN 1 ELSE 0 
            END AS flag_r01_amount_anomaly,

            -- R02: Velocity Anomaly (>= 4 giao dịch trong 10 phút) -> +40 điểm
            CASE 
                WHEN w.tx_count_10m >= 4 THEN 1 ELSE 0 
            END AS flag_r02_velocity_spike,

            -- R03: Untrusted Device (Chỉ kiểm tra is_trusted_device = 0 để không phạt nhầm khi khách quay lại thiết bị cũ) -> +25 điểm
            CASE 
                WHEN w.is_trusted_device = 0 THEN 1 ELSE 0 
            END AS flag_r03_untrusted_device,

            -- R04: Unusual Location (Khác thành phố cư trú) -> +20 điểm
            CASE 
                WHEN w.location_city != w.home_city THEN 1 ELSE 0 
            END AS flag_r04_unusual_location,

            -- R05: Unusual Transaction Time (01:00 - 04:59 sáng) -> +15 điểm
            CASE 
                WHEN EXTRACT(HOUR FROM w.transaction_time) BETWEEN 1 AND 4 THEN 1 ELSE 0 
            END AS flag_r05_odd_hour,

            -- R06: AUSTRAC Structuring Behaviour (Chia nhỏ tiền mặt ATM né ngưỡng 10k) -> +65 điểm
            CASE 
                WHEN w.channel = 'ATM' AND w.direction = 'INBOUND' 
                     AND (w.atm_structuring_count_24h >= 2 OR w.atm_structuring_sum_24h >= 6000)
                     AND w.amount BETWEEN 2500 AND 9999
                THEN 1 ELSE 0 
            END AS flag_r06_austrac_structuring,

            -- R07: Rapid Fund Movement / Mule Account (Tiền lớn vừa vào hoặc rút ra ngay trong <= 10 phút) -> +55 điểm
            CASE 
                WHEN (w.direction = 'INBOUND' AND w.amount >= 10000 AND w.channel = 'PayID')
                  OR (w.direction = 'OUTBOUND' AND w.prev_direction = 'INBOUND' 
                      AND w.prev_amount >= 10000 
                      AND DATE_DIFF('minute', w.prev_tx_time, w.transaction_time) <= 10)
                THEN 1 ELSE 0 
            END AS flag_r07_rapid_fund_movement,

            -- R08: High-Risk Merchant / Category (Crypto, Gambling, Offshore Remit với tiền lớn) -> +45 điểm
            CASE 
                WHEN w.merchant_risk_level = 'HIGH' AND w.amount >= 2500 THEN 1 ELSE 0 
            END AS flag_r08_high_risk_merchant
        FROM cte_behavioral_windows w
    )

    -- TẦNG 4: Tổng hợp Risk Score (0 - 100) và nối chuỗi giải trình quy tắc vi phạm
    SELECT 
        f.*,
        LEAST(100, 
            (f.flag_r01_amount_anomaly * 25) +
            (f.flag_r02_velocity_spike * 40) +
            (f.flag_r03_untrusted_device * 25) +
            (f.flag_r04_unusual_location * 20) +
            (f.flag_r05_odd_hour * 15) +
            (f.flag_r06_austrac_structuring * 65) +
            (f.flag_r07_rapid_fund_movement * 55) +
            (f.flag_r08_high_risk_merchant * 45)
        ) AS risk_score,

        (f.flag_r01_amount_anomaly + f.flag_r02_velocity_spike + f.flag_r03_untrusted_device + 
         f.flag_r04_unusual_location + f.flag_r05_odd_hour + f.flag_r06_austrac_structuring + 
         f.flag_r07_rapid_fund_movement + f.flag_r08_high_risk_merchant) AS rule_count,

        ARRAY_TO_STRING(LIST_FILTER([
            CASE WHEN f.flag_r01_amount_anomaly = 1 THEN 'R01:Amount_Anomaly' END,
            CASE WHEN f.flag_r02_velocity_spike = 1 THEN 'R02:Velocity_Spike' END,
            CASE WHEN f.flag_r03_untrusted_device = 1 THEN 'R03:Untrusted_Device' END,
            CASE WHEN f.flag_r04_unusual_location = 1 THEN 'R04:Unusual_Location' END,
            CASE WHEN f.flag_r05_odd_hour = 1 THEN 'R05:Odd_Hour_1AM_4AM' END,
            CASE WHEN f.flag_r06_austrac_structuring = 1 THEN 'R06:AUSTRAC_Structuring' END,
            CASE WHEN f.flag_r07_rapid_fund_movement = 1 THEN 'R07:Rapid_Mule_Movement' END,
            CASE WHEN f.flag_r08_high_risk_merchant = 1 THEN 'R08:High_Risk_Merchant' END
        ], lambda x: x IS NOT NULL), ' | ') AS triggered_rules
    FROM cte_rule_flags f;