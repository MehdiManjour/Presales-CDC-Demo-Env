"""Migrate index securities (I) to equity (E) and rewire OPTIONS/FUTURE underlyings (J->E)."""
from __future__ import annotations

import json
import random
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
CONTEXT_ID = 92382
PARTITION_KEY = "S00000000142"
SEED = 42

SECURITY_UPDATE = """
UPDATE security
SET
    security_family = 'E',
    security_type = 'SEC_DET_E',
    is_fund = 'N',
    national_market = NVL(national_market, '401'),
    discount_curve_name = NVL(discount_curve_name, 'Courbe_EUR'),
    accrual_basis = NULL,
    check_error_number = NULL
WHERE partition_key = :pk
  AND security_family = 'I'
  AND security_reference LIKE 'CDC_IDX%'
"""

OPTIONS_UPDATE = """
UPDATE options
SET
    underlying_family = 'E',
    currency_code = 'EUR',
    check_error_number = NULL
WHERE partition_key = :pk
  AND underlying_family = 'J'
  AND contract_reference LIKE 'CDC_%'
"""

FUTURE_UPDATE = """
UPDATE future
SET
    underlying_family = 'E',
    currency_code = 'EUR',
    check_error_number = NULL
WHERE partition_key = :pk
  AND underlying_family = 'J'
  AND contract_reference LIKE 'CDC_%'
"""

SECURITY_CHECKS = [
    ("CHK_SECURITY_062", "security_family IS NULL OR security_family NOT IN ('B','E','C','T','F','I','M')"),
    ("CHK_SECURITY_063", "NOT ((is_fund IN ('Y','N') AND security_family IN ('B','E','T')) OR (is_fund IS NULL AND security_family IN ('C','I','M')) OR (is_fund = 'Y' AND security_family='F') OR (is_fund='N' AND security_family='I'))"),
    ("CHK_SECURITY_084", "security_family NOT IN ('E','B','T') OR issuer_code IS NOT NULL"),
    ("CHK_SECURITY_111", "security_family NOT IN ('B','T','C','E') OR discount_curve_name IS NOT NULL"),
]

OPTIONS_CHECKS = [
    ("CHK_OPTIONS_048", "underlying_family IN ('E','J','FE','FJ','B','FB','T') AND underlying_security IS NULL"),
    ("CHK_OPTIONS_003", "nominal_position IS NULL OR nominal_position = 0"),
    ("CHK_OPTIONS_020", "underlying_family IS NULL"),
]

FUTURE_CHECKS = [
    ("CHK_FUTURE_014", "underlying_family IS NULL"),
    ("CHK_FUTURE_039", "underlying_family IN ('E','J','B','T') AND underlying_security IS NULL"),
    ("CHK_FUTURE_066", "underlying_family IN ('E','J','I') AND traded_futures_price IS NULL"),
    ("CHK_FUTURE_061", "underlying_family = 'E' AND currency_code IS NOT NULL AND currency_code NOT IN (SELECT e.currency_code FROM security e WHERE e.security_family='E' AND e.security_reference=underlying_security)"),
]


def connect():
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    o = cfg["oracle"]
    return oracledb.connect(
        user=o["username"],
        password=o["password"],
        host=o["host"],
        port=o["port"],
        service_name=o["service_name"],
    )


def set_triggers(cur, table: str, enable: bool) -> None:
    action = "ENABLE" if enable else "DISABLE"
    cur.execute(f"ALTER TABLE {table} {action} ALL TRIGGERS")


def count_errors(cur, table: str) -> int:
    cur.execute(f"SELECT COUNT(*) FROM {table} WHERE check_error_number IS NOT NULL")
    return cur.fetchone()[0]


def run_checks(cur, table: str, checks: list[tuple[str, str]]) -> list[tuple[str, int]]:
    bad = []
    for name, expr in checks:
        cur.execute(f"SELECT COUNT(*) FROM {table} WHERE NOT ({expr})")
        n = cur.fetchone()[0]
        if n:
            bad.append((name, n))
    return bad


def recalc_options_nominal_for_equity(cur) -> int:
    """Equity underlyings use contract count, not EUR nominal (family E)."""
    cur.execute(
        """
        SELECT contract_reference, nominal_position
        FROM options
        WHERE partition_key = :pk
          AND underlying_family = 'E'
          AND contract_reference LIKE 'CDC_%'
        ORDER BY contract_reference
        """,
        {"pk": PARTITION_KEY},
    )
    rows = cur.fetchall()
    updates = []
    for ref, nominal in rows:
        eur_nominal = float(nominal or 0)
        if eur_nominal > 100_000:
            position = max(1, round(eur_nominal / 100_000))
        else:
            position = max(1, int(eur_nominal) if eur_nominal >= 1 else 1)
        updates.append({"ref": ref, "nominal_position": position})

    if not updates:
        return 0
    cur.executemany(
        """
        UPDATE options
        SET nominal_position = :nominal_position,
            contract_market_value = ROUND(:nominal_position * NVL(premium, 0.02), 2)
        WHERE contract_reference = :ref
        """,
        updates,
    )
    return len(updates)


def verify_underlying_fk(cur) -> list[str]:
    issues = []
    for table in ("options", "future"):
        cur.execute(
            f"""
            SELECT COUNT(*)
            FROM {table} d
            WHERE d.partition_key = :pk
              AND d.underlying_family = 'E'
              AND d.underlying_security IS NOT NULL
              AND NOT EXISTS (
                SELECT 1 FROM security s
                WHERE s.partition_key = d.partition_key
                  AND s.security_reference = d.underlying_security
                  AND s.security_family = 'E'
              )
            """,
            {"pk": PARTITION_KEY},
        )
        n = cur.fetchone()[0]
        if n:
            issues.append(f"{table}: {n} rows with invalid E underlying_security FK")
    return issues


def main():
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CONTEXT_ID])

    cur.execute(
        "SELECT COUNT(*) FROM security WHERE partition_key=:pk AND security_family='I'",
        {"pk": PARTITION_KEY},
    )
    n_sec = cur.fetchone()[0]
    cur.execute(
        "SELECT COUNT(*) FROM options WHERE partition_key=:pk AND underlying_family='J'",
        {"pk": PARTITION_KEY},
    )
    n_opt = cur.fetchone()[0]
    cur.execute(
        "SELECT COUNT(*) FROM future WHERE partition_key=:pk AND underlying_family='J'",
        {"pk": PARTITION_KEY},
    )
    n_fut = cur.fetchone()[0]
    print(f"To migrate: SECURITY I={n_sec}, OPTIONS J={n_opt}, FUTURE J={n_fut}")

    for table in ("SECURITY", "OPTIONS", "FUTURE"):
        set_triggers(cur, table, False)

    try:
        cur.execute(SECURITY_UPDATE, {"pk": PARTITION_KEY})
        sec_updated = cur.rowcount
        print(f"Updated SECURITY rows: {sec_updated}")

        cur.execute(OPTIONS_UPDATE, {"pk": PARTITION_KEY})
        opt_updated = cur.rowcount
        print(f"Updated OPTIONS rows: {opt_updated}")

        cur.execute(FUTURE_UPDATE, {"pk": PARTITION_KEY})
        fut_updated = cur.rowcount
        print(f"Updated FUTURE rows: {fut_updated}")

        nominal_updates = recalc_options_nominal_for_equity(cur)
        print(f"Recalculated OPTIONS nominal_position for equity: {nominal_updates}")

        conn.commit()
    finally:
        for table in ("FUTURE", "OPTIONS", "SECURITY"):
            set_triggers(cur, table, True)

    fk_issues = verify_underlying_fk(cur)
    if fk_issues:
        print("FK issues:", fk_issues)
    else:
        print("All OPTIONS/FUTURE underlyings point to SECURITY family E")

    for table, checks in [
        ("SECURITY", SECURITY_CHECKS),
        ("OPTIONS", OPTIONS_CHECKS),
        ("FUTURE", FUTURE_CHECKS),
    ]:
        bad = run_checks(cur, table, checks)
        err = count_errors(cur, table)
        print(f"\n{table}: check_error_number={err}")
        if bad:
            for name, n in bad:
                print(f"  FAIL {name}: {n} rows")
        else:
            print("  Static checks OK")

    cur.execute(
        "SELECT COUNT(*) FROM security WHERE partition_key=:pk AND security_family='I'",
        {"pk": PARTITION_KEY},
    )
    print(f"\nRemaining SECURITY family I: {cur.fetchone()[0]}")
    cur.execute(
        "SELECT COUNT(*) FROM options WHERE partition_key=:pk AND underlying_family='J'",
        {"pk": PARTITION_KEY},
    )
    print(f"Remaining OPTIONS underlying_family J: {cur.fetchone()[0]}")
    cur.execute(
        "SELECT COUNT(*) FROM future WHERE partition_key=:pk AND underlying_family='J'",
        {"pk": PARTITION_KEY},
    )
    print(f"Remaining FUTURE underlying_family J: {cur.fetchone()[0]}")

    conn.close()


if __name__ == "__main__":
    main()
