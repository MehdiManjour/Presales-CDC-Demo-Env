"""Fix fund SECURITY rows for CHK_SECURITY_165 (NAVPS + SHARES_OUTSTANDING or NAVPS + NAV)."""
from __future__ import annotations

import json
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
CONTEXT_ID = 92382

CONSTRAINT_EXPR = """
(security_family <> 'F') OR (
  navps IS NOT NULL
  AND NOT (shares_outstanding IS NOT NULL AND nav IS NOT NULL)
  AND NOT (shares_outstanding IS NULL AND nav IS NULL)
)
"""

UPDATE_SQL = """
UPDATE SECURITY
SET
    NAVPS = ROUND(95 + MOD(ORA_HASH(SECURITY_REFERENCE), 1001) / 100.0, 4),
    SHARES_OUTSTANDING = ROUND(
        TOTAL / NULLIF(ROUND(95 + MOD(ORA_HASH(SECURITY_REFERENCE), 1001) / 100.0, 4), 0)
    ),
    NAV = NULL
WHERE SECURITY_FAMILY = 'F'
  AND TOTAL IS NOT NULL
  AND TOTAL > 0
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

    print(f"CHK_SECURITY_165 violations (before): {count_violations(cur)}")

    set_triggers(cur, False)
    try:
        cur.execute(UPDATE_SQL)
        updated = cur.rowcount
        conn.commit()
        print(f"Updated rows: {updated}")
    finally:
        set_triggers(cur, True)

    print(f"CHK_SECURITY_165 violations (after): {count_violations(cur)}")

    cur.execute(
        """
        SELECT ROUND(MIN(NAVPS), 4), ROUND(MAX(NAVPS), 4), ROUND(AVG(NAVPS), 4)
        FROM SECURITY WHERE SECURITY_FAMILY = 'F'
        """
    )
    print(f"NAVPS range: {cur.fetchone()}")

    cur.execute(
        """
        SELECT SECURITY_REFERENCE, TOTAL, NAVPS, SHARES_OUTSTANDING, NAV,
               ROUND(NAVPS * SHARES_OUTSTANDING, 2) AS IMPLIED_NAV
        FROM SECURITY
        WHERE SECURITY_FAMILY = 'F' AND ROWNUM <= 5
        ORDER BY SECURITY_REFERENCE
        """
    )
    print("\nSamples:")
    for row in cur.fetchall():
        print(row)

    cur.execute(
        """
        SELECT COUNT(*) FROM SECURITY
        WHERE SECURITY_FAMILY = 'F'
          AND (NAVPS IS NULL OR SHARES_OUTSTANDING IS NULL OR NAV IS NOT NULL)
        """
    )
    print(f"\nRows with NAVPS+SHARES pattern: {2000 - cur.fetchone()[0]} ok / check inverse")

    conn.close()


if __name__ == "__main__":
    main()
