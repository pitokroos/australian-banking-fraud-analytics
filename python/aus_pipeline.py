# %%
# CELL 1
import os
import random
from datetime import datetime, timedelta
import numpy as np
import pandas as pd

# ==============================================================================
# CẤU HÌNH HỆ THỐNG & CỐ ĐỊNH SEED (REPRODUCIBILITY)
# ==============================================================================
np.random.seed(42)
random.seed(42)

BASE_DIR = (
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if "__file__" in globals()
    else r"C:\Users\ThisPC\Downloads\australian-banking-fraud-analytics"
)
OUTPUT_DIR = os.path.join(BASE_DIR, "data", "raw")
os.makedirs(OUTPUT_DIR, exist_ok=True)

NUM_CUSTOMERS = 1000
START_DATE = datetime(2026, 7, 1, 0, 0, 0)
END_DATE = datetime(2026, 9, 30, 23, 59, 59)  # 92 ngày (Quý 3/2026)

print("=" * 75)
print("KHỞI TẠO HỆ THỐNG DỮ LIỆU: AUSTRALIAN BANKING FRAUD ANALYTICS PLATFORM")
print("=" * 75)

# ==============================================================================
# 1. TẠO BẢNG DIM_DATE (Chuẩn hóa chiều thời gian cho Power BI & SQL)
# ==============================================================================
date_list = []
curr_d = START_DATE.date()
while curr_d <= END_DATE.date():
    date_list.append({
        "date_key": int(curr_d.strftime("%Y%m%d")),
        "full_date": curr_d.strftime("%Y-%m-%d"),
        "day_of_week": curr_d.isoweekday(),
        "day_name": curr_d.strftime("%A"),
        "is_weekend": 1 if curr_d.isoweekday() in (6, 7) else 0,
        "month_num": curr_d.month,
        "month_name": curr_d.strftime("%B"),
        "quarter": f"Q{(curr_d.month - 1) // 3 + 1}",
        "year": curr_d.year
    })
    curr_d += timedelta(days=1)

df_dim_date = pd.DataFrame(date_list)

# ==============================================================================
# 2. TẠO BẢNG DIM_CUSTOMER (Hồ sơ khách hàng Úc & Phân tầng rủi ro KYC)
# ==============================================================================
aus_locations = [
    ("VIC", "Melbourne", 0.32),
    ("NSW", "Sydney", 0.35),
    ("QLD", "Brisbane", 0.15),
    ("WA", "Perth", 0.10),
    ("SA", "Adelaide", 0.08)
]
states, cities, loc_probs = zip(*aus_locations)

customers = []
for i in range(1, NUM_CUSTOMERS + 1):
    idx_loc = np.random.choice(len(aus_locations), p=loc_probs)
    segment = np.random.choice(["RETAIL", "SME_BUSINESS", "WEALTH_PRIVATE"], p=[0.78, 0.15, 0.07])
    
    # Định mức chi tiêu cơ sở (Baseline) theo phân khúc khách hàng
    if segment == "RETAIL":
        base_mean = round(random.uniform(25.0, 95.0), 2)
    elif segment == "SME_BUSINESS":
        base_mean = round(random.uniform(250.0, 900.0), 2)
    else:
        base_mean = round(random.uniform(400.0, 1500.0), 2)

    customers.append({
        "customer_id": f"CUST_{i:05d}",
        "age_group": np.random.choice(["18-25", "26-40", "41-60", "60+"], p=[0.18, 0.37, 0.30, 0.15]),
        "state": states[idx_loc],
        "home_city": cities[idx_loc],
        "customer_segment": segment,
        "kyc_status": np.random.choice(["VERIFIED", "ENHANCED_DD"], p=[0.92, 0.08]),
        "risk_profile": np.random.choice(["LOW", "MEDIUM", "HIGH"], p=[0.75, 0.20, 0.05]),
        "_base_mean": base_mean  # Cột nội bộ hỗ trợ sinh giao dịch, sẽ xóa khi xuất CSV
    })

df_dim_customer = pd.DataFrame(customers)

# ==============================================================================
# 3. TẠO BẢNG DIM_ACCOUNT (Chuẩn mã BSB 08x-xxx của NAB)
# ==============================================================================
accounts = []
for i, cust in enumerate(customers, start=1):
    open_dt = START_DATE - timedelta(days=random.randint(30, 1800))
    accounts.append({
        "account_id": f"ACC_{i:06d}",
        "customer_id": cust["customer_id"],
        "bsb_number": f"08{random.randint(2, 6)}{random.randint(0, 9)}-{random.randint(100, 999)}",
        "account_type": "Business Everyday" if cust["customer_segment"] == "SME_BUSINESS" 
                        else np.random.choice(["Classic Banking", "iSaver", "Reward Saver"], p=[0.65, 0.25, 0.10]),
        "open_date": open_dt.strftime("%Y-%m-%d"),
        "opening_balance_aud": round(random.uniform(1500.0, 65000.0), 2)
    })

df_dim_account = pd.DataFrame(accounts)

# ==============================================================================
# 4. TẠO BẢNG DIM_DEVICE (Thiết bị định danh & Thiết bị lạ của tội phạm)
# ==============================================================================
devices = []
# Mỗi khách hàng có 1 thiết bị chính đáng tin cậy
for i in range(1, NUM_CUSTOMERS + 1):
    devices.append({
        "device_id": f"DEV_{i:05d}",
        "device_type": np.random.choice(["Mobile_iOS", "Mobile_Android", "Desktop_Web"], p=[0.52, 0.38, 0.10]),
        "is_trusted_device": 1,
        "security_posture": "CLEAN"
    })

# Tạo 50 thiết bị lạ / giả lập phục vụ các kịch bản tấn công
for j in range(1, 51):
    devices.append({
        "device_id": f"DEV_UNTRUSTED_{j:03d}",
        "device_type": np.random.choice(["Emulator_Android", "Unknown_Linux_Bot", "Tor_Browser_Web", "New_Mobile_iOS"]),
        "is_trusted_device": 0,
        "security_posture": np.random.choice(["COMPROMISED_IP", "TOR_EXIT_NODE", "UNRECOGNIZED_DEVICE"])
    })

df_dim_device = pd.DataFrame(devices)

# ==============================================================================
# 5. TẠO BẢNG DIM_MERCHANT (Đối tác thanh toán & Danh mục rủi ro cao)
# ==============================================================================
merchants_data = [
    ("MERCH_001", "Woolworths Supermarkets", "GROCERY_RETAIL", "LOW", "AU"),
    ("MERCH_002", "Coles Express", "GROCERY_RETAIL", "LOW", "AU"),
    ("MERCH_003", "Bunnings Warehouse", "HOME_IMPROVEMENT", "LOW", "AU"),
    ("MERCH_004", "7-Eleven Fuel & Store", "FUEL_CONVENIENCE", "LOW", "AU"),
    ("MERCH_005", "Transport for NSW / Myki", "PUBLIC_TRANSPORT", "LOW", "AU"),
    ("MERCH_006", "JB Hi-Fi Electronics", "ELECTRONICS", "MEDIUM", "AU"),
    ("MERCH_007", "Apple Store Australia", "ELECTRONICS", "MEDIUM", "AU"),
    ("MERCH_008", "Qantas Airways", "TRAVEL_AIRLINES", "MEDIUM", "AU"),
    ("MERCH_009", "NAB Branch & ATM Network", "CASH_ATM_SERVICES", "MEDIUM", "AU"),
    ("MERCH_010", "Peer-to-Peer PayID/Osko Transfer", "P2P_TRANSFER", "MEDIUM", "AU"),
    ("MERCH_011", "CryptoVault Offshore Exchange", "CRYPTO_EXCHANGE", "HIGH", "CY"),
    ("MERCH_012", "BitFast Digital Assets", "CRYPTO_EXCHANGE", "HIGH", "SC"),
    ("MERCH_013", "LuckySpin International Gaming", "OFFSHORE_GAMBLING", "HIGH", "MT"),
    ("MERCH_014", "GlobalWire Instant Remit", "UNREGULATED_REMITTANCE", "HIGH", "VG"),
    ("MERCH_015", "Royal Gold Bullion Dealers", "PRECIOUS_METALS", "HIGH", "AU")
]
df_dim_merchant = pd.DataFrame(
    merchants_data, 
    columns=["merchant_id", "merchant_name", "category", "risk_level", "country_code"]
)

low_med_merchants = ["MERCH_001", "MERCH_002", "MERCH_003", "MERCH_004", "MERCH_005", "MERCH_010"]
high_value_legit_merchants = ["MERCH_006", "MERCH_007", "MERCH_008"]
high_risk_merchants = ["MERCH_011", "MERCH_012", "MERCH_013", "MERCH_014", "MERCH_015"]

# ==============================================================================
# 6. TẠO BẢNG FACT_TRANSACTIONS (Hành vi thường + Vùng xám + 5 Kịch bản Fraud)
# ==============================================================================
transactions = []
tx_counter = 1
regular_channels = ["EFTPOS", "PayID", "Osko", "Internet Banking", "ATM"]

# --- 6.1. Sinh giao dịch hợp pháp thường ngày (Normal Baseline Behaviour) ---
for idx, cust in enumerate(customers):
    acc_id = f"ACC_{idx + 1:06d}"
    dev_id = f"DEV_{idx + 1:05d}"
    home_city = cust["home_city"]
    base_mean = cust["_base_mean"]
    base_std = base_mean * 0.22

    num_tx = random.randint(50, 75)
    curr_time = START_DATE + timedelta(hours=random.randint(1, 24))

    for _ in range(num_tx):
        curr_time += timedelta(hours=random.randint(12, 42), minutes=random.randint(1, 59))
        if curr_time > END_DATE:
            break
        # Giữ giao dịch thông thường diễn ra vào ban ngày (07:00 - 22:00)
        if curr_time.hour < 7 or curr_time.hour > 22:
            curr_time = curr_time.replace(hour=random.randint(8, 20))

        amt = round(max(4.50, np.random.normal(base_mean, base_std)), 2)
        merch = random.choice(low_med_merchants)
        chan = "Osko" if merch == "MERCH_010" else np.random.choice(["EFTPOS", "PayID", "Internet Banking"], p=[0.6, 0.25, 0.15])

        transactions.append({
            "transaction_id": f"TX_{tx_counter:08d}",
            "account_id": acc_id,
            "date_key": int(curr_time.strftime("%Y%m%d")),
            "transaction_time": curr_time,
            "direction": "OUTBOUND",
            "amount": amt,
            "channel": chan,
            "device_id": dev_id,
            "merchant_id": merch,
            "location_city": home_city,
            "is_fraud_actual": 0,
            "fraud_scenario": "LEGIT_NORMAL"
        })
        tx_counter += 1

# Chia nhóm tài khoản để cài cắm (Không chồng chéo kịch bản)
all_indices = list(range(NUM_CUSTOMERS))
random.shuffle(all_indices)

noise_indices = all_indices[0:45]        # 45 khách hàng hợp pháp có giao dịch đột biến (False Positive Traps)
ato_indices = all_indices[45:60]         # 15 vụ Account Takeover
velocity_indices = all_indices[60:72]    # 12 vụ Velocity Attack (60-72 giao dịch)
structuring_indices = all_indices[72:84] # 12 vụ Structuring AML (36-48 giao dịch)
mule_indices = all_indices[84:94]        # 10 vụ Mule Rapid Movement (20 giao dịch)
scam_indices = all_indices[94:106]       # 12 vụ High-Risk Merchant / Crypto Scam (24-36 giao dịch)

# --- 6.2. Cài cắm "Vùng xám" (Legitimate Anomalies -> Tạo False Positives thực tế) ---
for idx in noise_indices:
    acc_id = f"ACC_{idx + 1:06d}"
    dev_id = f"DEV_{idx + 1:05d}"
    home_city = customers[idx]["home_city"]
    base_mean = customers[idx]["_base_mean"]
    noise_time = START_DATE + timedelta(days=random.randint(20, 85), hours=random.randint(10, 19), minutes=random.randint(1, 55))

    # Khách hàng thật mua đồ điện tử đắt tiền hoặc vé máy bay (Gấp 6 - 10 lần bình thường)
    transactions.append({
        "transaction_id": f"TX_{tx_counter:08d}",
        "account_id": acc_id,
        "date_key": int(noise_time.strftime("%Y%m%d")),
        "transaction_time": noise_time,
        "direction": "OUTBOUND",
        "amount": round(base_mean * random.uniform(6.0, 10.0), 2),
        "channel": "EFTPOS",
        "device_id": dev_id,
        "merchant_id": random.choice(high_value_legit_merchants),
        "location_city": home_city,
        "is_fraud_actual": 0,
        "fraud_scenario": "LEGIT_HIGH_VALUE_NOISE"
    })
    tx_counter += 1

# --- 6.3. KỊCH BẢN 1: Account Takeover (ATO - 15 vụ) ---
# Đặc trưng: Thiết bị lạ + Giờ khuya (01h-04h sáng) + Khác thành phố + Số tiền cực lớn
for idx in ato_indices:
    acc_id = f"ACC_{idx + 1:06d}"
    ato_time = START_DATE + timedelta(days=random.randint(15, 88), hours=random.choice([1, 2, 3, 4]), minutes=random.randint(5, 55))
    untrusted_dev = f"DEV_UNTRUSTED_{random.randint(1, 50):03d}"
    foreign_city = random.choice(["Overseas_IP", "Unknown_VPN", "Gold Coast", "Hobart"])

    transactions.append({
        "transaction_id": f"TX_{tx_counter:08d}",
        "account_id": acc_id,
        "date_key": int(ato_time.strftime("%Y%m%d")),
        "transaction_time": ato_time,
        "direction": "OUTBOUND",
        "amount": round(random.uniform(5500.0, 14500.0), 2),
        "channel": random.choice(["PayID", "Internet Banking"]),
        "device_id": untrusted_dev,
        "merchant_id": random.choice(["MERCH_010", "MERCH_014"]),
        "location_city": foreign_city,
        "is_fraud_actual": 1,
        "fraud_scenario": "ACCOUNT_TAKEOVER"
    })
    tx_counter += 1

# --- 6.4. KỊCH BẢN 2: Velocity Spike Attack (12 vụ, mỗi vụ 5-6 lệnh trong < 10 phút) ---
for idx in velocity_indices:
    acc_id = f"ACC_{idx + 1:06d}"
    burst_base_time = START_DATE + timedelta(days=random.randint(15, 88), hours=random.randint(9, 21), minutes=random.randint(0, 40))
    bot_dev = f"DEV_UNTRUSTED_{random.randint(1, 50):03d}"
    burst_count = random.randint(5, 6)

    for step in range(burst_count):
        tx_time = burst_base_time + timedelta(minutes=step * random.randint(1, 2), seconds=random.randint(5, 50))
        transactions.append({
            "transaction_id": f"TX_{tx_counter:08d}",
            "account_id": acc_id,
            "date_key": int(tx_time.strftime("%Y%m%d")),
            "transaction_time": tx_time,
            "direction": "OUTBOUND",
            "amount": round(random.uniform(650.0, 1400.0), 2),
            "channel": "Osko",
            "device_id": bot_dev,
            "merchant_id": "MERCH_010",
            "location_city": "Overseas_IP",
            "is_fraud_actual": 1,
            "fraud_scenario": "VELOCITY_ATTACK"
        })
        tx_counter += 1

# --- 6.5. KỊCH BẢN 3: Structuring / Smurfing AML (12 vụ chia nhỏ tiền mặt né ngưỡng 10,000 AUD) ---
for idx in structuring_indices:
    acc_id = f"ACC_{idx + 1:06d}"
    dev_id = f"DEV_{idx + 1:05d}"
    home_city = customers[idx]["home_city"]
    struct_base_time = START_DATE + timedelta(days=random.randint(15, 85), hours=9, minutes=random.randint(10, 45))
    
    # 3 giao dịch ATM liên tiếp trong 12 giờ, mỗi giao dịch 3,100 - 3,330 AUD (dưới 10,000 AUD nhưng tổng ~ 9,600 - 9,980 AUD)
    for s in range(3):
        tx_time = struct_base_time + timedelta(hours=s * random.randint(2, 4), minutes=random.randint(5, 40))
        transactions.append({
            "transaction_id": f"TX_{tx_counter:08d}",
            "account_id": acc_id,
            "date_key": int(tx_time.strftime("%Y%m%d")),
            "transaction_time": tx_time,
            "direction": "INBOUND",
            "amount": round(random.uniform(3100.0, 3320.0), 2),
            "channel": "ATM",
            "device_id": dev_id,
            "merchant_id": "MERCH_009",
            "location_city": home_city,
            "is_fraud_actual": 1,
            "fraud_scenario": "STRUCTURING_AML"
        })
        tx_counter += 1

# --- 6.6. KỊCH BẢN 4: Mule Account Rapid Movement (10 vụ nhận tiền lớn & chuyển đi ngay sau 3 phút) ---
for idx in mule_indices:
    acc_id = f"ACC_{idx + 1:06d}"
    dev_id = f"DEV_{idx + 1:05d}"
    home_city = customers[idx]["home_city"]
    mule_in_time = START_DATE + timedelta(days=random.randint(20, 85), hours=random.randint(10, 17), minutes=random.randint(5, 45))
    mule_amount = round(random.uniform(12000.0, 24000.0), 2)

    # Lệnh 1: Tiền đổ vào tài khoản (INBOUND)
    transactions.append({
        "transaction_id": f"TX_{tx_counter:08d}",
        "account_id": acc_id,
        "date_key": int(mule_in_time.strftime("%Y%m%d")),
        "transaction_time": mule_in_time,
        "direction": "INBOUND",
        "amount": mule_amount,
        "channel": "PayID",
        "device_id": dev_id,
        "merchant_id": "MERCH_010",
        "location_city": home_city,
        "is_fraud_actual": 1,
        "fraud_scenario": "MULE_RAPID_MOVEMENT"
    })
    tx_counter += 1

    # Lệnh 2: Tẩu tán 98%-100% số tiền sang sàn Crypto / Remittance sau 2-5 phút (OUTBOUND)
    mule_out_time = mule_in_time + timedelta(minutes=random.randint(2, 5))
    transactions.append({
        "transaction_id": f"TX_{tx_counter:08d}",
        "account_id": acc_id,
        "date_key": int(mule_out_time.strftime("%Y%m%d")),
        "transaction_time": mule_out_time,
        "direction": "OUTBOUND",
        "amount": round(mule_amount * random.uniform(0.98, 1.0), 2),
        "channel": "Osko",
        "device_id": f"DEV_UNTRUSTED_{random.randint(1, 50):03d}",
        "merchant_id": random.choice(high_risk_merchants),
        "location_city": home_city,
        "is_fraud_actual": 1,
        "fraud_scenario": "MULE_RAPID_MOVEMENT"
    })
    tx_counter += 1

# --- 6.7. KỊCH BẢN 5: High-Risk Merchant / Crypto Investment Scam (12 vụ) ---
for idx in scam_indices:
    acc_id = f"ACC_{idx + 1:06d}"
    dev_id = f"DEV_{idx + 1:05d}"
    home_city = customers[idx]["home_city"]
    scam_base_time = START_DATE + timedelta(days=random.randint(18, 86), hours=random.randint(11, 22), minutes=random.randint(5, 50))

    # Khách hàng bị thao túng tâm lý, chuyển 2 khoản lớn liên tiếp vào sàn Crypto/Cờ bạc quốc tế
    for step in range(2):
        tx_time = scam_base_time + timedelta(hours=step * random.randint(1, 3))
        transactions.append({
            "transaction_id": f"TX_{tx_counter:08d}",
            "account_id": acc_id,
            "date_key": int(tx_time.strftime("%Y%m%d")),
            "transaction_time": tx_time,
            "direction": "OUTBOUND",
            "amount": round(random.uniform(3500.0, 8200.0), 2),
            "channel": "PayID",
            "device_id": dev_id,
            "merchant_id": random.choice(high_risk_merchants),
            "location_city": home_city,
            "is_fraud_actual": 1,
            "fraud_scenario": "HIGH_RISK_MERCHANT_SCAM"
        })
        tx_counter += 1

# ==============================================================================
# 7. CHUẨN HÓA THỨ TỰ THỜI GIAN & XUẤT 6 FILE CSV
# ==============================================================================
df_fact_tx = pd.DataFrame(transactions).sort_values("transaction_time").reset_index(drop=True)
# Cấp lại mã TX_ID theo đúng trình tự thời gian thực tế
df_fact_tx["transaction_id"] = [f"TX_{i:08d}" for i in range(1, len(df_fact_tx) + 1)]
df_fact_tx["transaction_time"] = df_fact_tx["transaction_time"].dt.strftime("%Y-%m-%d %H:%M:%S")

# Xóa cột tạm trước khi lưu dim_customer
df_dim_customer = df_dim_customer.drop(columns=["_base_mean"])

# Lưu toàn bộ 6 bảng ra thư mục data/raw/
df_dim_date.to_csv(f"{OUTPUT_DIR}/dim_date.csv", index=False)
df_dim_customer.to_csv(f"{OUTPUT_DIR}/dim_customer.csv", index=False)
df_dim_account.to_csv(f"{OUTPUT_DIR}/dim_account.csv", index=False)
df_dim_device.to_csv(f"{OUTPUT_DIR}/dim_device.csv", index=False)
df_dim_merchant.to_csv(f"{OUTPUT_DIR}/dim_merchant.csv", index=False)
df_fact_tx.to_csv(f"{OUTPUT_DIR}/fact_transactions.csv", index=False)

# ==============================================================================
# 8. BÁO CÁO KIỂM TOÁN DỮ LIỆU (DATA AUDIT SUMMARY)
# ==============================================================================
print(f"\n[THÀNH CÔNG] Đã xuất 6 file chuẩn Star Schema vào thư mục: ./{OUTPUT_DIR}/")
print("-" * 75)
print(f"1. dim_date.csv          : {len(df_dim_date):>8,} dòng (Lịch Quý 3/2026)")
print(f"2. dim_customer.csv      : {len(df_dim_customer):>8,} dòng (Khách hàng Úc)")
print(f"3. dim_account.csv       : {len(df_dim_account):>8,} dòng (Chuẩn BSB NAB 08x-xxx)")
print(f"4. dim_device.csv        : {len(df_dim_device):>8,} dòng (Trusted + 50 Untrusted Devices)")
print(f"5. dim_merchant.csv      : {len(df_dim_merchant):>8,} dòng (Phân tầng Risk LOW/MED/HIGH)")
print(f"6. fact_transactions.csv : {len(df_fact_tx):>8,} dòng (Giao dịch chuỗi thời gian)")
print("-" * 75)
print("PHÂN BỔ KỊCHBẢN TRONG BẢNG FACT_TRANSACTIONS:")
print(df_fact_tx.groupby(["is_fraud_actual", "fraud_scenario"]).size().to_string())
print("=" * 75)

# %%
# CELL 2
import os
import duckdb
import pandas as pd

# ==============================================================================
# CẤU HÌNH ĐƯỜNG DẪN CHUẨN XÁC TRÊN MÁY TÍNH
# ==============================================================================
BASE_DIR = (
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if "__file__" in globals()
    else r"C:\Users\ThisPC\Downloads\australian-banking-fraud-analytics"
)
DATA_RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
DB_PATH = os.path.join(BASE_DIR, "data", "warehouse.duckdb")

print("=" * 80)
print("NAB FRAUD ANALYTICS PLATFORM - ENTERPRISE DATA WAREHOUSE INITIALIZATION")
print("=" * 80)

# Kết nối vào DuckDB Warehouse
con = duckdb.connect(DB_PATH)

try:
    # --------------------------------------------------------------------------
    # BƯỚC 1: XÓA BẢNG CŨ (ĐẢM BẢO TÍNH IDEMPOTENCY - CHẠY LẠI NHIỀU LẦN KHÔNG LỖI)
    # --------------------------------------------------------------------------
    drop_tables = [
        "fact_fraud_alerts",
        "fact_transactions",
        "dim_account",
        "dim_customer",
        "dim_device",
        "dim_merchant",
        "dim_date"
    ]
    for tbl in drop_tables:
        con.execute(f"DROP TABLE IF EXISTS {tbl};")

    # --------------------------------------------------------------------------
    # BƯỚC 2: KHỞI TẠO CÁC BẢNG DIMENSION (DDL + PRIMARY KEY CONSTRAINTS)
    # --------------------------------------------------------------------------
    print("[1/4] Đang khởi tạo và nạp 5 bảng Dimension (dim_date, dim_customer, dim_account, dim_device, dim_merchant)...")

    # 2.1. Bảng dim_date
    con.execute(f"""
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
        FROM read_csv_auto('{DATA_RAW_DIR}/dim_date.csv');
    """)

    # 2.2. Bảng dim_customer
    con.execute(f"""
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
        FROM read_csv_auto('{DATA_RAW_DIR}/dim_customer.csv');
    """)

    # 2.3. Bảng dim_account (Chuẩn mã BSB ngân hàng Úc)
    con.execute(f"""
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
        FROM read_csv_auto('{DATA_RAW_DIR}/dim_account.csv');
    """)

    # 2.4. Bảng dim_device
    con.execute(f"""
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
        FROM read_csv_auto('{DATA_RAW_DIR}/dim_device.csv');
    """)

    # 2.5. Bảng dim_merchant
    con.execute(f"""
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
        FROM read_csv_auto('{DATA_RAW_DIR}/dim_merchant.csv');
    """)

    # --------------------------------------------------------------------------
    # BƯỚC 3: KHỞI TẠO FACT_TRANSACTIONS (SẮP XẾP VẬT LÝ TỐI ƯU WINDOW FUNCTIONS)
    # --------------------------------------------------------------------------
    print("[2/4] Đang nạp fact_transactions và tối ưu hóa cấu trúc lưu trữ theo chuỗi thời gian...")
    con.execute(f"""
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
        
        -- Nạp dữ liệu đồng thời sắp xếp vật lý theo (account_id, transaction_time)
        -- giúp tăng tốc tối đa cho các hàm OVER (PARTITION BY account_id ORDER BY transaction_time)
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
        FROM read_csv_auto('{DATA_RAW_DIR}/fact_transactions.csv')
        ORDER BY account_id, transaction_time;

        CREATE INDEX idx_fact_tx_acc_time ON fact_transactions(account_id, transaction_time);
        CREATE INDEX idx_fact_tx_date ON fact_transactions(date_key);
    """)

    # --------------------------------------------------------------------------
    # BƯỚC 4: DỰNG SẴN BẢNG FACT_FRAUD_ALERTS (PHỤC VỤ OPERATIONS & POWER BI)
    # --------------------------------------------------------------------------
    print("[3/4] Đang khởi tạo bảng đích fact_fraud_alerts (Sẵn sàng cho SQL Risk Scoring Engine)...")
    con.execute("""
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
            -- Các trường vận hành phục vụ Trang 4 Power BI (Operations & SLA)
            investigation_status VARCHAR NOT NULL,
            assigned_queue VARCHAR NOT NULL,
            sla_target_minutes INTEGER NOT NULL,
            actual_handling_minutes INTEGER,
            sla_breach_flag INTEGER,
            -- Cột đối soát chất lượng mô hình (Ground Truth Evaluation)
            is_confirmed_fraud INTEGER NOT NULL,
            actual_fraud_scenario VARCHAR NOT NULL
        );
    """)

    # --------------------------------------------------------------------------
    # BƯỚC 5: KIỂM TOÁN CHẤT LƯỢNG KHO DỮ LIỆU (AUTOMATED DATA QUALITY AUDIT)
    # --------------------------------------------------------------------------
    print("[4/4] Đang chạy quy trình kiểm toán toàn vẹn dữ liệu (Data Quality Gate)...\n")
    
    audit_df = con.execute("""
        SELECT '1. dim_date' AS table_name, COUNT(*) AS row_count FROM dim_date
        UNION ALL SELECT '2. dim_customer', COUNT(*) FROM dim_customer
        UNION ALL SELECT '3. dim_account', COUNT(*) FROM dim_account
        UNION ALL SELECT '4. dim_device', COUNT(*) FROM dim_device
        UNION ALL SELECT '5. dim_merchant', COUNT(*) FROM dim_merchant
        UNION ALL SELECT '6. fact_transactions', COUNT(*) FROM fact_transactions
        UNION ALL SELECT '7. fact_fraud_alerts (Empty Target)', COUNT(*) FROM fact_fraud_alerts
        ORDER BY table_name;
    """).df()
    print(audit_df.to_string(index=False))

    # Kiểm tra toàn vẹn tham chiếu 4 chiều (4-Way Foreign Key Integrity Check)
    integrity_Result = con.execute("""
        SELECT 
            SUM(CASE WHEN a.account_id IS NULL THEN 1 ELSE 0 END) AS orphan_accounts,
            SUM(CASE WHEN c.customer_id IS NULL THEN 1 ELSE 0 END) AS orphan_customers,
            SUM(CASE WHEN d.device_id IS NULL THEN 1 ELSE 0 END) AS orphan_devices,
            SUM(CASE WHEN m.merchant_id IS NULL THEN 1 ELSE 0 END) AS orphan_merchants,
            SUM(CASE WHEN dt.date_key IS NULL THEN 1 ELSE 0 END) AS orphan_dates,
            SUM(t.amount) AS total_volume_aud
        FROM fact_transactions t
        LEFT JOIN dim_account a ON t.account_id = a.account_id
        LEFT JOIN dim_customer c ON a.customer_id = c.customer_id
        LEFT JOIN dim_device d ON t.device_id = d.device_id
        LEFT JOIN dim_merchant m ON t.merchant_id = m.merchant_id
        LEFT JOIN dim_date dt ON t.date_key = dt.date_key;
    """).fetchone()

    total_orphans = sum(integrity_Result[0:5])
    total_aud = integrity_Result[5]

    print("-" * 80)
    print(f"Tổng giá trị giao dịch toàn hệ thống : ${total_aud:,.2f} AUD")
    if total_orphans == 0:
        print("[AUDIT PASS] 100% Star Schema Referential Integrity (0 bản ghi mồ côi trên cả 5 chiều).")
    else:
        print(f"[AUDIT FAIL] Phát hiện {total_orphans} lỗi liên kết khóa ngoại!")
    print("=" * 80)

finally:
    # Luôn đảm bảo đóng kết nối kể cả khi có lỗi xảy ra (Tránh khóa file .duckdb)
    con.close()
    print("Đã đóng kết nối an toàn. Kho dữ liệu sẵn sàng cho Giai đoạn 3: SQL Risk Scoring Engine!")

# %%
# CELL 3
import os
import duckdb
import pandas as pd

BASE_DIR = (
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if "__file__" in globals()
    else r"C:\Users\ThisPC\Downloads\australian-banking-fraud-analytics"
)
DB_PATH = os.path.join(BASE_DIR, "data", "warehouse.duckdb")
SQL_DIR = os.path.join(BASE_DIR, "sql")
os.makedirs(SQL_DIR, exist_ok=True)

con = duckdb.connect(DB_PATH)

try:
    print("=" * 85)
    print("GIAI ĐOẠN 3: THỰC THI ADVANCED SQL RISK SCORING ENGINE & THRESHOLD OPTIMIZATION")
    print("=" * 85)

    # --------------------------------------------------------------------------
    # 1. TRUY VẤN SQL TRỌNG TÂM: TÍNH TOÁN ĐẶC TRƯNG HÀNH VI & CHẤM ĐIỂM RỦI RO
    # --------------------------------------------------------------------------
    risk_scoring_sql = """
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
    """

    con.execute(risk_scoring_sql)

    with open(os.path.join(SQL_DIR, "03_fraud_risk_scoring_engine.sql"), "w", encoding="utf-8") as f:
        f.write(risk_scoring_sql.strip())

    # --------------------------------------------------------------------------
    # 2. PHÂN TÍCH ĐÁNH ĐỔI NGƯỠNG (TRANSACTION-LEVEL & FINANCIAL EXPOSURE)
    # --------------------------------------------------------------------------
    print("\n[PHÂN TÍCH 1] ĐÁNH ĐỔI NGƯỠNG THEO TỪNG GIAO DỊCH (TRANSACTION-LEVEL):")
    print("-" * 85)
    sensitivity_df = con.execute("""
        WITH thresholds AS (
            SELECT UNNEST([25, 45, 60, 75, 85]) AS cutoff_threshold
        )
        SELECT 
            t.cutoff_threshold AS "Threshold (>=",
            COUNT(CASE WHEN s.risk_score >= t.cutoff_threshold THEN 1 END) AS "Total Alerts",
            COUNT(CASE WHEN s.risk_score >= t.cutoff_threshold AND s.is_fraud_actual = 1 THEN 1 END) AS "True Fraud TX",
            COUNT(CASE WHEN s.risk_score >= t.cutoff_threshold AND s.is_fraud_actual = 0 THEN 1 END) AS "False Positives",
            ROUND(
                COUNT(CASE WHEN s.risk_score >= t.cutoff_threshold AND s.is_fraud_actual = 1 THEN 1 END) * 100.0 / 
                NULLIF(SUM(s.is_fraud_actual), 0), 2
            ) AS "TX Recall (%)",
            ROUND(
                COUNT(CASE WHEN s.risk_score >= t.cutoff_threshold AND s.is_fraud_actual = 0 THEN 1 END) * 100.0 / 
                NULLIF(COUNT(CASE WHEN s.risk_score >= t.cutoff_threshold THEN 1 END), 0), 2
            ) AS "False Positive Rate (%)",
            ROUND(SUM(CASE WHEN s.risk_score >= t.cutoff_threshold AND s.is_fraud_actual = 1 THEN s.amount ELSE 0 END), 2) AS "Prevented Loss ($)"
        FROM thresholds t
        CROSS JOIN temp_scored_transactions s
        GROUP BY t.cutoff_threshold
        ORDER BY t.cutoff_threshold;
    """).df()
    print(sensitivity_df.to_string(index=False))

    # --------------------------------------------------------------------------
    # 2B. PHÂN TÍCH THEO VỤ VIỆC (INCIDENT-LEVEL RECALL - 61 VỤ GIAN LẬN)
    # --------------------------------------------------------------------------
    print("\n[PHÂN TÍCH 2] TỶ LỆ PHÁT HIỆN THEO VỤ VIỆC (INCIDENT-LEVEL RECALL):")
    print("-" * 85)
    incident_df = con.execute("""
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
            t.cutoff_threshold AS "Threshold (>=",
            COUNT(*) AS "Total Incidents",
            COUNT(CASE WHEN i.max_incident_score >= t.cutoff_threshold THEN 1 END) AS "Incidents Captured",
            ROUND(
                COUNT(CASE WHEN i.max_incident_score >= t.cutoff_threshold THEN 1 END) * 100.0 / COUNT(*), 2
            ) AS "Incident Recall (%)"
        FROM thresholds t
        CROSS JOIN incident_max_score i
        GROUP BY t.cutoff_threshold
        ORDER BY t.cutoff_threshold;
    """).df()
    print(incident_df.to_string(index=False))

    # --------------------------------------------------------------------------
    # 3. NẠP DỮ LIỆU VÀO BẢNG FACT_FRAUD_ALERTS (TÁCH RÕ TRẠNG THÁI & SLA)
    # --------------------------------------------------------------------------
    con.execute("DELETE FROM fact_fraud_alerts;")
    con.execute("""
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
            -- Tách rõ RESOLVED_CONFIRMED vs RESOLVED_FALSE_POSITIVE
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
            -- Chỉ ghi nhận thời gian xử lý thực tế & cờ SLA breach cho các hồ sơ đã đóng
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
    """)

    # --------------------------------------------------------------------------
    # 4. KIỂM TRA KẾT QUẢ BẢNG FACT_FRAUD_ALERTS VỪA SINH RA
    # --------------------------------------------------------------------------
    print("\n" + "=" * 85)
    print("THỐNG KÊ BẢNG FACT_FRAUD_ALERTS SAU KHI CHẠY ENGINE (THEO RISK TIER):")
    print("=" * 85)
    alerts_summary = con.execute("""
        SELECT 
            risk_tier,
            COUNT(*) AS total_alerts,
            SUM(is_confirmed_fraud) AS true_fraud_cases,
            COUNT(*) - SUM(is_confirmed_fraud) AS false_positives,
            SUM(amount) AS total_flagged_aud,
            ROUND(AVG(actual_handling_minutes), 1) AS avg_handling_mins_resolved,
            SUM(sla_breach_flag) AS sla_breaches_resolved
        FROM fact_fraud_alerts
        GROUP BY risk_tier
        ORDER BY MIN(risk_score) DESC;
    """).df()
    print(alerts_summary.to_string(index=False))

    PROCESSED_DIR = os.path.join(BASE_DIR, "data", "processed")
    os.makedirs(PROCESSED_DIR, exist_ok=True)
    for tbl in ["dim_date", "dim_customer", "dim_account", "dim_device", "dim_merchant", "fact_transactions", "fact_fraud_alerts"]:
        con.execute(f"COPY {tbl} TO '{PROCESSED_DIR}/{tbl}.csv' (HEADER, DELIMITER ',');")
    
    print("-" * 85)
    print(f"[HOÀN TẤT] Đã lưu file SQL tại: ./sql/03_fraud_risk_scoring_engine.sql")
    print(f"[HOÀN TẤT] Đã xuất 7 bảng sạch ra: ./data/processed/ sẵn sàng cho Power BI!")
    print("=" * 85)

finally:
    con.close()