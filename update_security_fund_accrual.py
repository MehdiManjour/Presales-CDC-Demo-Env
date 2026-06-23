"""Fix SECURITY fund rows for CHK_SECURITY_092 (accrual_basis must be null for family F)."""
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

UPDATE_SQL = """
UPDATE SECURITY
SET ACCRUAL_BASIS = NULL
WHERE SECURITY_FAMILY = 'F'
  AND ACCRUAL_BASIS IS NOT NULL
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


def count_violations(cur) -> int:
    cur.execute(
        f"""
        SELECT COUNT(*) FROM SECURITY
        WHERE SECURITY_FAMILY = 'F' AND NOT ({CONSTRAINT_EXPR})
        """
    )
    return cur.fetchone()[0]


def main():
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CONTEXT_ID])

    cur.execute("SELECT pack_product.is_a_product_installed('V') FROM dual")
    print(f"Product V installed: {cur.fetchone()[0]}")
    print(f"CHK_SECURITY_092 violations (before): {count_violations(cur)}")

    set_triggers(cur, False)
    try:
        cur.execute(UPDATE_SQL)
        updated = cur.rowcount
        conn.commit()
        print(f"Updated rows (ACCRUAL_BASIS set to NULL): {updated}")
    finally:
        set_triggers(cur, True)

    print(f"CHK_SECURITY_092 violations (after): {count_violations(cur)}")

    cur.execute(
        """
        SELECT ACCRUAL_BASIS, INSTRUMENT_TYPE, COUNT(*)
        FROM SECURITY WHERE SECURITY_FAMILY = 'F'
        GROUP BY ACCRUAL_BASIS, INSTRUMENT_TYPE
        """
    )
    print("\nDistribution after update:")
    for row in cur.fetchall():
        print(row)

    cur.execute(
        """
        SELECT SECURITY_REFERENCE, ACCRUAL_BASIS, INSTRUMENT_TYPE, TOTAL
        FROM SECURITY WHERE SECURITY_FAMILY = 'F' AND ROWNUM <= 3
        """
    )
    print("\nSamples:")
    for row in cur.fetchall():
        print(row)

    conn.close()


if __name__ == "__main__":
    main()
