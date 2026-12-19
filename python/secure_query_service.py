"""Secure parameterized query service for Australian Banking Fraud Analytics.

Demonstrates Goal 2 (SFIA 9: SCTY) controls aligned with ACSC Access Control
principles and APRA CPS 234:
  1. Environment-variable configuration loading (no hardcoded paths or secrets).
  2. Role-based least-privilege view routing via an explicit allow-list.
  3. Strict input validation and parameterized SQL queries to prevent SQLi.
  4. Automated verification mode (`--self-test`) checking masking and SQLi safety.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import duckdb

VALID_STATES = frozenset({"VIC", "NSW", "QLD", "WA", "SA"})
VALID_TIERS = frozenset({"CRITICAL", "HIGH", "MEDIUM"})

# Explicit role-to-query mapping prevents unvalidated SQL identifier interpolation.
ROLE_ALERTS_SOURCE = {
    "bi_analyst": "vw_analyst_alerts_redacted",
    "aml_investigator": "fact_fraud_alerts",
}


def load_env_file(env_path: Path) -> Dict[str, str]:
    """Parse KEY=VALUE pairs from a local .env file without extra packages."""
    loaded: Dict[str, str] = {}
    if not env_path.exists():
        return loaded

    for raw_line in env_path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value
            loaded[key] = value
    return loaded


def get_runtime_config(repo_root: Path) -> Dict[str, str]:
    """Load runtime database path and security role from environment variables."""
    load_env_file(repo_root / ".env")
    raw_db = os.getenv("DUCKDB_PATH", "data/warehouse.duckdb")
    db_path = Path(raw_db)
    if not db_path.is_absolute():
        db_path = (repo_root / db_path).resolve()

    role = os.getenv("APP_ROLE", "bi_analyst").strip().lower()
    if role not in ROLE_ALERTS_SOURCE:
        raise ValueError(
            f"Unsupported APP_ROLE '{role}'. "
            f"Allowed roles: {sorted(ROLE_ALERTS_SOURCE)}"
        )

    return {"db_path": str(db_path), "role": role}


def apply_masking_views(con: duckdb.DuckDBPyConnection, sql_file: Path) -> None:
    """Create or replace PII-masked analytical views in DuckDB."""
    ddl_script = sql_file.read_text(encoding="utf-8-sig")
    con.execute(ddl_script)


def query_alerts_secure(
    con: duckdb.DuckDBPyConnection,
    role: str,
    min_score: int = 60,
    state: Optional[str] = None,
    risk_tier: Optional[str] = None,
    limit: int = 20,
) -> List[Dict[str, Any]]:
    """Query fraud alerts using strict validation and parameterized SQL binding."""
    if role not in ROLE_ALERTS_SOURCE:
        raise ValueError(f"Unauthorised role requested: {role}")
    if not isinstance(min_score, int) or not (0 <= min_score <= 100):
        raise ValueError("min_score must be an integer between 0 and 100.")
    if not isinstance(limit, int) or not (1 <= limit <= 500):
        raise ValueError("limit must be an integer between 1 and 500.")

    params: List[Any] = [min_score]
    clauses: List[str] = ["risk_score >= ?"]

    if state is not None:
        normalized_state = state.strip().upper()
        if normalized_state not in VALID_STATES:
            raise ValueError(
                f"Invalid Australian state filter '{state}'. "
                f"Allowed values: {sorted(VALID_STATES)}"
            )
        clauses.append("state = ?")
        params.append(normalized_state)

    if risk_tier is not None:
        normalized_tier = risk_tier.strip().upper()
        if normalized_tier not in VALID_TIERS:
            raise ValueError(
                f"Invalid risk_tier '{risk_tier}'. "
                f"Allowed values: {sorted(VALID_TIERS)}"
            )
        clauses.append("risk_tier = ?")
        params.append(normalized_tier)

    where_sql = " AND ".join(clauses)
    params.append(limit)

    if role == "bi_analyst":
        sql = (
            "SELECT alert_id, masked_account_id, customer_token, state, "
            "customer_segment, risk_score, risk_tier, amount, channel, "
            "investigation_status, assigned_queue "
            f"FROM vw_analyst_alerts_redacted WHERE {where_sql} "
            "ORDER BY risk_score DESC, alert_time DESC LIMIT ?"
        )
    else:
        sql = (
            "SELECT fa.alert_id, fa.account_id, fa.customer_id, c.state, "
            "c.customer_segment, fa.risk_score, fa.risk_tier, fa.amount, "
            "fa.channel, fa.investigation_status, fa.assigned_queue "
            "FROM fact_fraud_alerts fa "
            "INNER JOIN dim_customer c ON fa.customer_id = c.customer_id "
            f"WHERE {where_sql.replace('state =', 'c.state =')} "
            "ORDER BY fa.risk_score DESC, fa.alert_time DESC LIMIT ?"
        )

    cursor = con.execute(sql, params)
    columns = [desc[0] for desc in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def run_security_self_test(repo_root: Path, masking_sql: Path) -> None:
    """Verify PII redaction and SQL injection resistance against DuckDB."""
    cfg = get_runtime_config(repo_root)
    con = duckdb.connect(cfg["db_path"])
    try:
        apply_masking_views(con, masking_sql)

        # Test 1: Masked view hides raw customer_id and account_id
        rows = query_alerts_secure(
            con, role="bi_analyst", min_score=60, state="VIC", limit=5
        )
        assert len(rows) > 0, "Expected at least one VIC alert at score >= 60."
        for row in rows:
            assert row["customer_token"].startswith("TOK_"), (
                "Customer token malformed."
            )
            assert "****" in row["masked_account_id"], "Account ID not masked."
            assert "customer_id" not in row, "Raw customer_id leaked to BI analyst."

        # Test 2: SQL injection payload is blocked by strict allow-list validation
        sqli_payload = "VIC' OR '1'='1"
        blocked = False
        try:
            query_alerts_secure(con, role="bi_analyst", state=sqli_payload)
        except ValueError:
            blocked = True
        assert blocked, "SQLi payload should have been rejected by input validation."

        # Test 3: Direct parameterized query safely treats injection string as literal
        literal_count = con.execute(
            "SELECT COUNT(*) FROM vw_analyst_alerts_redacted WHERE state = ?",
            [sqli_payload],
        ).fetchone()[0]
        assert literal_count == 0, "Parameterized query failed to neutralize payload."

        print(
            "[SECURITY TEST PASS] PII masking, RBAC view routing, and SQLi checks OK."
        )
        print(f"Sample masked alert: {rows[0]}")
    finally:
        con.close()


def main() -> None:
    """CLI entrypoint for querying masked alerts or running security self-tests."""
    parser = argparse.ArgumentParser(
        description="Secure parameterized query service for Fraud Analytics DuckDB."
    )
    parser.add_argument(
        "--repo-root",
        default=str(Path(__file__).resolve().parent.parent),
        help="Repository root containing data/warehouse.duckdb and sql/.",
    )
    parser.add_argument(
        "--masking-sql",
        default=None,
        help="Path to 05_security_pii_masking_and_rbac.sql.",
    )
    parser.add_argument("--min-score", type=int, default=60)
    parser.add_argument("--state", type=str, default=None)
    parser.add_argument("--risk-tier", type=str, default=None)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    repo_root = Path(args.repo_root).resolve()
    masking_sql = (
        Path(args.masking_sql).resolve()
        if args.masking_sql
        else repo_root / "sql" / "05_security_pii_masking_and_rbac.sql"
    )

    if args.self_test:
        run_security_self_test(repo_root, masking_sql)
        return

    cfg = get_runtime_config(repo_root)
    con = duckdb.connect(cfg["db_path"])
    try:
        apply_masking_views(con, masking_sql)
        results = query_alerts_secure(
            con,
            role=cfg["role"],
            min_score=args.min_score,
            state=args.state,
            risk_tier=args.risk_tier,
            limit=args.limit,
        )
        for item in results:
            print(item)
    finally:
        con.close()


if __name__ == "__main__":
    main()
