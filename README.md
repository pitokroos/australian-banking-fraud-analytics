# Australian Banking Fraud Early Warning & AML Analytics Platform

[![Fraud Analytics CI](https://github.com/pitokroos/australian-banking-fraud-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/pitokroos/australian-banking-fraud-analytics/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

An end-to-end **Fraud Detection, AML/CTF Structuring Surveillance, and Risk Operations Analytics** solution modeled on Australian retail and business banking rails (**NPP Osko**, **PayID**, **EFTPOS**, **Internet Banking**, **ATM**) and **AUSTRAC Suspicious Matter Report (SMR)** compliance workflows.

The project spans **synthetic Star Schema data engineering**, a **DuckDB analytical warehouse**, a **4-tier SQL behavioral risk scoring engine** (`R01`–`R08` without data leakage), a **5-page Power BI Desktop executive workbook** (`nab_fraud_early_warning.pbix`), and a **standalone interactive HTML5 analytics web application** built 1:1 from the Power BI report layout and DAX semantic model.

---

## Key Highlights & Business Outcomes

| Dimension | Metric / Finding |
| :--- | :--- |
| **Coverage (Q3 2026)** | **62,499** transactions (`$14,240,134.86` AUD) · **92** days (`14` calendar weeks) · **1,000** customers · **1,000** NAB-formatted accounts (`08x-xxx`) · **1,050** devices · **15** merchants |
| **Ground-Truth Fraud** | **160** confirmed fraud transactions across **61** compromised accounts totaling **`$826,830.09` AUD** exposure + **45** grey-area high-value legitimate traps (`LEGIT_HIGH_VALUE_NOISE`) |
| **Optimal Policy (`Score ≥ 60`)** | **109** alerts raised · **100.0% Incident Recall** (`61/61` accounts caught) · **68.1% TX Recall** (`109/160` TX) · **0.0% False Positive Rate** (`100.0%` precision) · **`$734,967.59` AUD** loss prevented (`88.9%` of total exposure) |
| **Instant Rail Risk** | **79.7%** of prevented fraud loss at `≥ 60` flows through real-time NPP rails (**Osko** & **PayID**); **50.5%** of alerts originate from untrusted endpoints (Emulators, Tor Exit Nodes, Linux Bots) |
| **Segment Paradox** | **Retail** generates only **25.2%** of total payment volume (`$3.59M` of `$14.24M`) yet absorbs **80.4%** of total fraud dollar exposure (`$664.45K` of `$826.83K`) |
| **Geographic Risk** | **Victoria (VIC)** leads fraud dollar exposure (`$331,361.55` across 59 fraud TX) ahead of **NSW** (`$220,471.28` across 60 fraud TX) |
| **Operations & SLA Insight** | Raising cutoff `25 → 60` cuts required backlog staffing from **3.9 → 2.3 FTE** (3-day recovery, 90m AHT, Fair Work Australia `456 min/day`), yet absolute SLA breaches stay flat at **60 cases** (raising breach rate `47.6% → 80.0%`). AI Copilot triage (cutting AHT toward `45m`) is required to clear the **Priority Fraud Ops** (`30m` SLA) bottleneck |

---

## Architecture & Data Pipeline

```mermaid
flowchart LR
    A["Python Data Generator<br/>(python/aus_pipeline.py)"] -->|6 Raw Star Schema CSVs| B["DuckDB Data Warehouse<br/>(data/warehouse.duckdb)"]
    B -->|4-Tier SQL Window Engine<br/>R01–R08 + Sensitivity Audit| C["sql/01..04_*.sql"]
    C -->|Populate fact_fraud_alerts<br/>184 Alerts at Score >= 25| B
    B -->|Export 7 Clean Tables| D["data/processed/*.csv"]
    D -->|Import & DAX Measures| E["Power BI Report<br/>(powerbi/nab_fraud_early_warning.pbix)"]
    B -->|Multi-Dimensional Cubes| F["Interactive HTML5 Platform<br/>(fraud_early_warning...html)"]
    E -.->|1:1 Theme, Layout & DAX Parity| F
```

---

## Star Schema Data Model

The analytical warehouse (`data/warehouse.duckdb`) implements a strict 7-table Star Schema verified with **0 referential integrity orphans** across all dimensions:

```mermaid
erDiagram
    dim_customer ||--o{ dim_account : "owns (customer_id)"
    dim_account ||--o{ fact_transactions : "executes (account_id)"
    dim_date ||--o{ fact_transactions : "occurs_on (date_key)"
    dim_device ||--o{ fact_transactions : "originates_from (device_id)"
    dim_merchant ||--o{ fact_transactions : "paid_to (merchant_id)"
    fact_transactions ||--o| fact_fraud_alerts : "flags (transaction_id)"
    dim_account ||--o{ fact_fraud_alerts : "flagged_account (account_id)"
    dim_customer ||--o{ fact_fraud_alerts : "flagged_customer (customer_id)"
```

| Table | Role | Row Count | Key Attributes |
| :--- | :--- | ---: | :--- |
| `dim_customer` | Dimension | 1,000 | `customer_id`, `age_group`, `state` (`NSW/VIC/QLD/WA/SA`), `home_city`, `customer_segment` (`RETAIL/SME_BUSINESS/WEALTH_PRIVATE`), `kyc_status`, `risk_profile` |
| `dim_account` | Dimension | 1,000 | `account_id`, `customer_id`, `bsb_number` (`08x-xxx`), `account_type` (`Classic Banking`, `iSaver`, `Business Everyday`, `Reward Saver`), `opening_balance_aud` |
| `dim_device` | Dimension | 1,050 | `device_id`, `device_type` (`Mobile_iOS`, `Mobile_Android`, `Desktop_Web`, `Emulator_Android`, `Tor_Browser_Web`, `Unknown_Linux_Bot`, `New_Mobile_iOS`), `is_trusted_device`, `security_posture` |
| `dim_merchant` | Dimension | 15 | `merchant_id`, `merchant_name`, `category`, `risk_level` (`LOW/MEDIUM/HIGH`), `country_code` (`AU/CY/SC/MT/VG`) |
| `dim_date` | Dimension | 92 | `date_key`, `full_date` (`2026-07-01` – `2026-09-30`), `day_of_week`, `day_name`, `is_weekend`, `month_num`, `month_name`, `quarter`, `year` |
| `fact_transactions` | Fact | 62,499 | `transaction_id`, `account_id`, `date_key`, `transaction_time`, `direction`, `amount`, `channel`, `device_id`, `merchant_id`, `location_city`, `is_fraud_actual`, `fraud_scenario` |
| `fact_fraud_alerts` | Fact | 184 | `alert_id`, `transaction_id`, `risk_score`, `risk_tier`, `triggered_rules`, `investigation_status`, `assigned_queue`, `sla_target_minutes`, `actual_handling_minutes`, `sla_breach_flag` |

---

## Fraud Typologies & Grey-Area Traps

To evaluate precision and recall realistically rather than against trivially separable anomalies, `python/aus_pipeline.py` embeds **5 real-world fraud/AML attack patterns** alongside **45 legitimate spending spikes**:

| Scenario Label | Fraud? | Transactions | Accounts | Exposure ($ AUD) | Behavioral Signature |
| :--- | :---: | ---: | ---: | ---: | :--- |
| `LEGIT_NORMAL` | No | 62,294 | 1,000 | `$13,344,340.95` | Daytime baseline spending (`07:00–22:00`) aligned with segment profile |
| `LEGIT_HIGH_VALUE_NOISE` | No | 45 | 45 | `$68,963.82` | **False-Positive Trap:** 6–10× normal spend at `JB Hi-Fi`, `Apple Store`, or `Qantas` from trusted device & home city |
| `MULE_RAPID_MOVEMENT` | Yes | 20 | 10 | `$363,950.07` | High-value inbound `PayID` (`$12K–$24K`) followed within `2–5` mins by `98%–100%` outbound `Osko` to high-risk merchant |
| `ACCOUNT_TAKEOVER` | Yes | 15 | 15 | `$144,237.99` | Untrusted device + odd hours (`01:00–04:59`) + foreign/VPN location + `$5.5K–$14.5K` outbound |
| `HIGH_RISK_MERCHANT_SCAM` | Yes | 24 | 12 | `$133,621.08` | Authorized Push Payment (APP) / Crypto scam: 2 consecutive `$3.5K–$8.2K` `PayID` transfers to offshore crypto/gambling |
| `STRUCTURING_AML` | Yes | 36 | 12 | `$115,642.75` | **AUSTRAC Smurfing:** 3 consecutive inbound ATM cash deposits (`$3.1K–$3.32K` each) within 12h staying under `$10K` TTR threshold |
| `VELOCITY_ATTACK` | Yes | 65 | 12 | `$69,378.20` | Automated bot burst: 5–6 rapid `Osko` transfers (`$650–$1,400`) inside `< 10` minutes from untrusted device |

---

## SQL Behavioral Risk Scoring Engine (`sql/03_fraud_risk_scoring_engine.sql`)

The scoring engine operates in **4 CTE layers** directly inside DuckDB without data leakage (`ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING` excludes the current transaction from baseline mean and standard deviation):

| Rule Code | Rule Name | Window / Condition | Weight |
| :--- | :--- | :--- | ---: |
| `R01` | `Amount_Anomaly` | Rolling 30-TX Z-score `> 3.5` and `amount >= $1,500` | **+25** |
| `R02` | `Velocity_Spike` | `>= 4` transactions in sliding `10 MINUTE` `RANGE` window per account | **+40** |
| `R03` | `Untrusted_Device` | `is_trusted_device = 0` (`Emulator`, `Tor`, `Linux Bot`, `New iOS`) | **+25** |
| `R04` | `Unusual_Location` | `location_city != home_city` (Overseas IP, VPN, interstate) | **+20** |
| `R05` | `Odd_Hour_1AM_4AM` | Transaction timestamp hour between `01:00` and `04:59` | **+15** |
| `R06` | `AUSTRAC_Structuring` | Inbound ATM `$2,500–$9,999` with `>= 2` deposits or `>= $6,000` within `24 HOUR` `RANGE` | **+65** |
| `R07` | `Rapid_Mule_Movement` | Inbound PayID `>= $10,000` or Outbound `<= 10 mins` after `>= $10,000` Inbound (`LAG`) | **+55** |
| `R08` | `High_Risk_Merchant` | `merchant_risk_level = 'HIGH'` and `amount >= $2,500` | **+45** |

Composite `risk_score = LEAST(100, SUM(triggered_weights))`. Transactions scoring `>= 25` generate alerts in `fact_fraud_alerts`, categorized into `CRITICAL` (`>= 80`, `30m` SLA), `HIGH` (`65–79`, `120m` SLA), and `MEDIUM` (`25–64`, `240m` SLA).

### Policy Threshold Sensitivity Matrix

| Cutoff (`Score ≥`) | Total Alerts | True Fraud TX | False Positives | Incident Recall | TX Recall | FPR | Precision | Prevented Loss ($ AUD) | Missed Loss ($ AUD) | Backlog | Investigated | SLA Breaches | Breach Rate | FTE Needed (3d, 90m) |
| :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **25** | 184 | 160 | 24 | 100.0% | 100.0% | 13.0% | 87.0% | `$826,830.09` | `$0.00` | 58 | 126 | 60 | 47.6% | 3.9 |
| **45** | 148 | 148 | 0 | 100.0% | 92.5% | 0.0% | 100.0% | `$788,090.18` | `$38,739.91` | 48 | 100 | 60 | 60.0% | 3.2 |
| **60 ★** | **109** | **109** | **0** | **100.0%** | **68.1%** | **0.0%** | **100.0%** | **`$734,967.59`** | **`$91,862.50`** | **34** | **75** | **60** | **80.0%** | **2.3** |
| **75** | 87 | 87 | 0 | 80.3% | 54.4% | 0.0% | 100.0% | `$611,285.72` | `$215,544.37` | 25 | 62 | 56 | 90.3% | 1.7 |
| **85** | 77 | 77 | 0 | 80.3% | 48.1% | 0.0% | 100.0% | `$428,403.83` | `$398,426.26` | 22 | 55 | 49 | 89.1% | 1.5 |

---

## Dashboard Pages & 1:1 Power BI / HTML5 Synchronization

Both `powerbi/nab_fraud_early_warning.pbix` and `powerbi/fraud_early_warning_analytics_platform_full_star_schema_edition.html` follow the **FraudOpsLedgerTheme** design system (`#1E2229` dark rail/header with `#C8102E` crimson accent, `#ECEEF2` canvas, `#FFFFFF` cards) and share the same global slicers (`State (AU)`, `Segment`, and `Risk score threshold (≥) 25 | 45 | 60 | 75 | 85`) across 5 pages:

1. **1. Overview** — 6-card KPI banner (`Transactions`, `Alerts raised`, `Fraud loss prevented`, `Incident recall`, `Transaction recall`, `False positive rate`), Policy Trade-Off Combo Chart (`Prevented loss ($ AUD)` bars + `TX recall (%)` and `False positive rate (%)` lines), Exposure Prevented vs. Missed column breakdown, 14-week Q3 2026 trend (`29 Jun *` – `28 Sep *`), and the 4-column side-by-side threshold ledger (`Score >=`, `TX recall`, `FPR`, `Prevented loss`).
2. **2. Investigate** — Risk Tier (`All`, `CRITICAL`, `HIGH`, `MEDIUM`) and Payment Channel (`All`, `Osko`, `PayID`, `Internet Banking`, `ATM`, `EFTPOS`) slicers with live `Matching alerts in queue` and `Open fraud exposure ($ AUD)` callouts; 8-column Priority Alert Queue paired with the forensic **AUSTRAC SMR Evidence Dossier**, 3 Forensic Cards (`Device`, `Security posture`, `Location`), 92-day **Spending Anomaly Benchmark** chart, and `Flagged amount vs account baseline` multiple callout.
3. **3. Patterns & 24/7** — 4 KPI cards (`Instant rail share of prevented loss`, `Alerts from untrusted devices`, `Alerts between 01:00 and 04:59`, `Fraud transactions, month on month`), 3 horizontal bar charts (`Prevented loss by payment rail`, `Confirmed fraud TX by typology`, `Top high-risk merchants by prevented loss`), and the **7×24 Day × Hour Matrix Heatmap** (`00:00 – 23:00`).
4. **4. Operations & SLA** — 5 KPI cards (`Active backlog`, `Alerts investigated`, `Average handling time (min)`, `SLA breach rate`, `FTE needed to clear backlog`), `Where the backlog sits, by queue` stacked bar chart, `SLA breaches by risk tier` bar chart, the interactive **Workforce Capacity Simulator** (`Target recovery days 1–10` and `Target average handling time 30–120 mins`), and the executive operational takeaway comparing policy thresholds `≥ 25` vs `≥ 60`.
5. **5. Portfolio & Dimensions** — 6-card Star Schema summary banner (`fact_transactions`, `fact_fraud_alerts`, `Total Fraud Exposure`, `Prevented Fraud Loss`, `Missed Fraud Loss`, `Incident Detection Rate`), Customer Segment Paradox chart (`Share of TX volume (%)` vs `Share of fraud exposure (%)`), State Geographic Risk combo chart (`Fraud exposure ($ AUD)` vs `Confirmed fraud TX`), and 3 dimension tables (`Account products & device ecosystem`, `Device security breakdown`, and `Complete merchant risk directory`).

---

## Repository Structure

```text
australian-banking-fraud-analytics/
├── data/
│   ├── raw/                                      # 6 raw Star Schema CSVs generated by Stage 1
│   ├── processed/                                # 7 clean CSVs exported from DuckDB for Power BI
│   └── warehouse.duckdb                          # DuckDB analytical database (7 tables + indexes)
├── python/
│   └── aus_pipeline.py                           # End-to-end generator, DuckDB ETL, audit & scoring pipeline
├── sql/
│   ├── 01_star_schema_ddl.sql                    # Star Schema DDL, CSV ingestion & time-series indexes
│   ├── 02_data_quality_audit.sql                 # Automated row-count & 5-way FK integrity gate
│   ├── 03_fraud_risk_scoring_engine.sql          # 4-tier SQL Window Function scoring query (R01–R08)
│   └── 04_threshold_optimization_and_alerts.sql  # Sensitivity matrix (25–85) & fact_fraud_alerts load
├── powerbi/
│   ├── nab_fraud_early_warning.pbix              # 5-page Power BI Desktop workbook (PBIR + SVG layouts)
│   └── fraud_early_warning_analytics_platform_full_star_schema_edition.html  # Interactive HTML5 web app
├── requirements.txt                              # Python package dependencies
└── readme.md                                     # Project documentation
```

---

## Quick Start

### 1. View the Interactive Analytics Web Platform (Zero Setup)
Open `powerbi/fraud_early_warning_analytics_platform_full_star_schema_edition.html` directly in any modern browser (Chrome, Edge, Firefox) to explore all 5 dashboard pages, switch policy cutoffs (`25–85`), filter by Australian state or customer segment, inspect AUSTRAC SMR dossiers, and simulate FTE capacity.

### 2. Open the Power BI Workbook
Open `powerbi/nab_fraud_early_warning.pbix` in **Power BI Desktop** (Windows). All data tables from `data/processed/` and registered SVG layout assets (`p1_bg.svg`–`p5_bg.svg` and `FraudOpsLedgerTheme.json`) are embedded in the workbook.

### 3. Reproduce the Data Warehouse & SQL Scoring Pipeline
Using the existing virtual environment (`.venv`) or any Python 3.10+ environment:

```powershell
# Activate virtual environment (Windows PowerShell)
.\.venv\Scripts\Activate.ps1

# Or install dependencies if creating a new environment
pip install -r requirements.txt

# Run full pipeline: raw CSV generation -> DuckDB warehouse build -> SQL risk scoring -> processed CSV export
python .\python\aus_pipeline.py
```

Running `aus_pipeline.py` uses fixed seeds (`np.random.seed(42)`, `random.seed(42)`) to deterministically reproduce the **62,499 transactions**, **184 alerts**, and **`$826,830.09` AUD** ground-truth fraud exposure.

---

## Governance, Cybersecurity, Containerisation & CI/CD Hardening

Extended via merged [Pull Request #1](https://github.com/pitokroos/australian-banking-fraud-analytics/pull/1) to embed regulated banking governance and production engineering controls across the analytical lifecycle:

| Pillar | Artifacts & Verification |
| :--- | :--- |
| **Ethics & Indigenous Data Governance** | [`docs/ethics_indigenous_reflection.md`](docs/ethics_indigenous_reflection.md) — Audits geographic representation bias (`NT`/`TAS`/`ACT` omission) and disparate-impact heuristic risks (`R03`/`R04`/`R06`) against **CARE**, **Maiam nayri Wingara (5D/BADDR)**, **AIATSIS (2020)**, **UNDRIP/FPIC**, **ACS Code of Ethics**, and **NAB Stretch RAP (2024–2027)**. |
| **Cybersecurity & Privacy (`APRA CPS 234` / `APP 11`)** | [`sql/05_security_pii_masking_and_rbac.sql`](sql/05_security_pii_masking_and_rbac.sql) (SHA-256 pseudonymised DuckDB views, BSB/account redaction, balance banding), [`sql/06_postgresql_rbac_reference.sql`](sql/06_postgresql_rbac_reference.sql) (default-deny PostgreSQL RBAC blueprint), [`.env.example`](.env.example), and [`python/secure_query_service.py`](python/secure_query_service.py) (allow-listed role routing & parameterised SQLi defence). |
| **Testing, Licensing & CI/CD** | [`LICENSE`](LICENSE) (MIT), [`Dockerfile`](Dockerfile) (non-root `appuser`), [`.flake8`](.flake8), [`tests/test_pipeline_security_and_quality.py`](tests/test_pipeline_security_and_quality.py) (`4/4 unittest` PASS), and [`.github/workflows/ci.yml`](.github/workflows/ci.yml) (strict `flake8`, ETL, `--self-test`, `unittest`, and non-root Docker smoke test). |

```powershell
# Verify PII masking, RBAC view routing & SQLi rejection
python .\python\secure_query_service.py --self-test

# Run automated data quality, threshold reconciliation & security unit tests
python -m unittest discover -s tests -v
```

> **Disclaimer:** All customer, account, BSB, merchant, and transaction records generated by `aus_pipeline.py` are **100% synthetic** for educational and portfolio demonstration purposes.
