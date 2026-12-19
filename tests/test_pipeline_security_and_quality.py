"""Automated data quality, security, and policy verification tests.

Verifies Goal 2 (PII masking, RBAC view separation, SQLi resistance),
Goal 3 (automated CI test gating), and Goal 4 (Star Schema integrity and
threshold policy reconciliation) directly against data/warehouse.duckdb.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import duckdb

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "python"))

import secure_query_service as sqs  # noqa: E402


class TestFraudAnalyticsGovernanceAndSecurity(unittest.TestCase):
    """End-to-end verification against the deterministic DuckDB warehouse."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.db_path = REPO_ROOT / "data" / "warehouse.duckdb"
        cls.masking_sql = REPO_ROOT / "sql" / "05_security_pii_masking_and_rbac.sql"
        if not cls.db_path.exists():
            raise FileNotFoundError(
                f"Warehouse not found at {cls.db_path}. "
                "Run python/aus_pipeline.py first."
            )
        cls.con = duckdb.connect(str(cls.db_path))
        sqs.apply_masking_views(cls.con, cls.masking_sql)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.con.close()

    def test_star_schema_zero_referential_orphans(self) -> None:
        """All 62,499 transactions must resolve cleanly across all 5 dimensions."""
        row = self.con.execute(
            """
            SELECT
                SUM(CASE WHEN a.account_id IS NULL THEN 1 ELSE 0 END),
                SUM(CASE WHEN c.customer_id IS NULL THEN 1 ELSE 0 END),
                SUM(CASE WHEN d.device_id IS NULL THEN 1 ELSE 0 END),
                SUM(CASE WHEN m.merchant_id IS NULL THEN 1 ELSE 0 END),
                SUM(CASE WHEN dt.date_key IS NULL THEN 1 ELSE 0 END),
                COUNT(*)
            FROM fact_transactions t
            LEFT JOIN dim_account a ON t.account_id = a.account_id
            LEFT JOIN dim_customer c ON a.customer_id = c.customer_id
            LEFT JOIN dim_device d ON t.device_id = d.device_id
            LEFT JOIN dim_merchant m ON t.merchant_id = m.merchant_id
            LEFT JOIN dim_date dt ON t.date_key = dt.date_key
            """
        ).fetchone()
        self.assertEqual(sum(row[:5]), 0, "Expected 0 FK orphans across Star Schema.")
        self.assertEqual(row[5], 62499, "Expected deterministic 62,499 transactions.")

    def test_optimal_policy_score_60_reconciliation(self) -> None:
        """Cutoff Score >= 60 must yield 109 alerts, 0 FP, and $734,967.59 prevented."""
        alerts, true_fraud, false_pos, prevented = self.con.execute(
            """
            SELECT
                COUNT(*),
                SUM(is_confirmed_fraud),
                COUNT(*) - SUM(is_confirmed_fraud),
                ROUND(SUM(CASE WHEN is_confirmed_fraud = 1 THEN amount ELSE 0 END), 2)
            FROM fact_fraud_alerts
            WHERE risk_score >= 60
            """
        ).fetchone()
        self.assertEqual(alerts, 109)
        self.assertEqual(true_fraud, 109)
        self.assertEqual(false_pos, 0)
        self.assertAlmostEqual(float(prevented), 734967.59, places=2)

    def test_pii_masking_views_hide_raw_identifiers(self) -> None:
        """Masked BI views must redact customer_id, account_id, BSB, and balances."""
        cust_cols = {
            desc[0]
            for desc in self.con.execute(
                "SELECT * FROM vw_analyst_customers_masked LIMIT 1"
            ).description
        }
        self.assertNotIn("customer_id", cust_cols)
        self.assertNotIn("home_city", cust_cols)
        self.assertIn("customer_token", cust_cols)

        acc_row = self.con.execute(
            "SELECT masked_account_id, masked_bsb, opening_balance_band "
            "FROM vw_analyst_accounts_masked LIMIT 1"
        ).fetchone()
        self.assertIn("****", acc_row[0])
        self.assertTrue(acc_row[1].endswith("*-***"))
        self.assertIn(acc_row[2], {"<$5K", "$5K-$20K", "$20K-$50K", "$50K+"})

    def test_rbac_role_separation_and_sqli_resistance(self) -> None:
        """BI role receives redacted rows; AML role sees IDs; SQLi is blocked."""
        bi_rows = sqs.query_alerts_secure(
            self.con, role="bi_analyst", min_score=60, state="VIC", limit=3
        )
        self.assertGreater(len(bi_rows), 0)
        self.assertNotIn("customer_id", bi_rows[0])
        self.assertTrue(bi_rows[0]["customer_token"].startswith("TOK_"))

        aml_rows = sqs.query_alerts_secure(
            self.con, role="aml_investigator", min_score=60, state="VIC", limit=3
        )
        self.assertGreater(len(aml_rows), 0)
        self.assertTrue(aml_rows[0]["customer_id"].startswith("CUST_"))

        with self.assertRaises(ValueError):
            sqs.query_alerts_secure(
                self.con, role="bi_analyst", state="VIC' OR '1'='1"
            )

        with self.assertRaises(ValueError):
            sqs.query_alerts_secure(self.con, role="superuser")


if __name__ == "__main__":
    unittest.main()
