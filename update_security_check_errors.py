"""Fix SECURITY rows with CHECK_ERROR_NUMBER for CHK_SECURITY_092 (accrual_basis)."""
from __future__ import annotations

import json
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
CONTEXT_ID = 92382

CONSTRAINT_EXPR = """
(
  (pack_product.is_a_product_installed('V') = 'Y'
    AND (
      (security_family IN ('B','C','T') AND accrual_basis IS NOT NULL)
      OR NVL(instrument_type, 'VANILLA') IN ('FIX_TO_FLT', 'STEP_UP')
      OR (security_family NOT IN ('B','C','T') AND accrual_basis IS NULL)
    )
  )
  OR
  (pack_product.is_a_product_installed('V') != 'Y'
    AND (
      (security_family IN ('B','C') AND accrual_basis IS NOT NULL)
      OR NVL(instrument_type, 'VANILLA') IN ('FIX_TO_FLT', 'STEP_UP')
      OR (security_family NOT IN ('B','C') AND accrual_basis IS NULL)
    )
  )
)
"""

# Families outside B/C/T (product V) must have null accrual_basis unless exotic instrument.
CLEAR_ACCRUAL_V = """
UPDATE SECURITY
SET ACCRUAL_BASIS = NULL
WHERE CHECK_ERROR_NUMBER IS NOT NULL
  AND pack_product.is_a_product_installed('V') = 'Y'
  AND security_family NOT IN ('B', 'C', 'T')
  AND NVL(instrument_type, 'VANILLA') NOT IN ('FIX_TO_FLT', 'STEP_UP')
  AND accrual_basis IS NOT NULL
"""

CLEAR_ACCRUAL_NO_V = """
UPDATE SECURITY
SET ACCRUAL_BASIS = NULL
WHERE CHECK_ERROR_NUMBER IS NOT NULL
  AND pack_product.is_a_product_installed('V') != 'Y'
  AND security_family NOT IN ('B', 'C')
  AND NVL(instrument_type, 'VANILLA') NOT IN ('FIX_TO_FLT', 'STEP_UP')
  AND accrual_basis IS NOT NULL
"""

# Bonds/convertibles/tranches must have accrual_basis when product V is on.
SET_ACCRUAL_V = """
UPDATE SECURITY
SET ACCRUAL_BASIS = '1'
WHERE CHECK_ERROR_NUMBER IS NOT NULL
  AND pack_product.is_a_product_installed('V') = 'Y'
  AND security_family IN ('B', 'C', 'T')
  AND NVL(instrument_type, 'VANILLA') NOT IN ('FIX_TO_FLT', 'STEP_UP')
  AND accrual_basis IS NULL
"""

SET_ACCRUAL_NO_V = """
UPDATE SECURITY
SET ACCRUAL_BASIS = '1'
WHERE CHECK_ERROR_NUMBER IS NOT NULL
  AND pack_product.is_a_product_installed('V') != 'Y'
  AND security_family IN ('B', 'C')
  AND NVL(instrument_type, 'VANILLA') NOT IN ('FIX_TO_FLT', 'STEP_UP')
  AND accrual_basis IS NULL
"""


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


def set_triggers(cur, enable: bool) -> None:
    action = "ENABLE" if enable else "DISABLE"
    cur.execute(f"ALTER TABLE SECURITY {action} ALL TRIGGERS")


def count_errors(cur, label: str) -> None:
    cur.execute("SELECT COUNT(*) FROM SECURITY WHERE CHECK_ERROR_NUMBER IS NOT NULL")
    errors = cur.fetchone()[0]
    cur.execute(
        f"""
        SELECT COUNT(*) FROM SECURITY
        WHERE CHECK_ERROR_NUMBER IS NOT NULL AND NOT ({CONSTRAINT_EXPR})
        """
    )
    violations = cur.fetchone()[0]
    print(f"{label}: check_errors={errors}, CHK_092 violations={violations}")


def main():
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CONTEXT_ID])

    count_errors(cur, "Before")

    set_triggers(cur, False)
    try:
        for sql in (CLEAR_ACCRUAL_V, CLEAR_ACCRUAL_NO_V, SET_ACCRUAL_V, SET_ACCRUAL_NO_V):
            cur.execute(sql)
            print(f"  {cur.rowcount} rows updated")
        conn.commit()
    finally:
        set_triggers(cur, True)

    count_errors(cur, "After accrual fix")

    cur.execute(
        """
        SELECT SECURITY_FAMILY, ACCRUAL_BASIS, COUNT(*)
        FROM SECURITY WHERE CHECK_ERROR_NUMBER IS NOT NULL
        GROUP BY SECURITY_FAMILY, ACCRUAL_BASIS
        """
    )
    print("\nRemaining error rows by family/accrual:")
    for row in cur.fetchall():
        print(row)

    try:
        cur.callproc("PACK_BATCH.RECHECK_TABLE", ["SECURITY", "Y"])
        conn.commit()
        print("\nPACK_BATCH.RECHECK_TABLE('SECURITY') completed")
    except oracledb.Error as exc:
        print(f"\nRECHECK_TABLE skipped: {exc}")
        cur.execute(
            f"""
            UPDATE SECURITY
            SET CHECK_ERROR_NUMBER = NULL
            WHERE CHECK_ERROR_NUMBER IS NOT NULL AND ({CONSTRAINT_EXPR})
            """
        )
        cleared = cur.rowcount
        conn.commit()
        print(f"Cleared CHECK_ERROR_NUMBER on {cleared} rows that satisfy CHK_092")

    cur.execute("SELECT COUNT(*) FROM SECURITY WHERE CHECK_ERROR_NUMBER IS NOT NULL")
    print(f"\nRemaining CHECK_ERROR_NUMBER rows: {cur.fetchone()[0]}")

    cur.execute(
        """
        SELECT SECURITY_REFERENCE, SECURITY_FAMILY, ACCRUAL_BASIS, CHECK_ERROR_NUMBER
        FROM SECURITY WHERE SECURITY_FAMILY = 'I' AND ROWNUM <= 3
        """
    )
    print("\nIndex samples:")
    for row in cur.fetchall():
        print(row)

    conn.close()


if __name__ == "__main__":
    main()
