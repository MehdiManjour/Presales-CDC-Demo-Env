"""Set realistic TOTAL (fund AUM) on SECURITY rows where SECURITY_FAMILY='F'."""
from __future__ import annotations

import json
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
CONTEXT_ID = 92382

UPDATE_SQL = """
UPDATE SECURITY s
SET TOTAL = ROUND(
    GREATEST(
        250000000,
        NVL(
            (
                SELECT sp.NOMINAL * (40 + MOD(ORA_HASH(s.SECURITY_REFERENCE), 121))
                FROM SECURITY_POSITIONS sp
                WHERE sp.SECURITY_REFERENCE = s.SECURITY_REFERENCE
                  AND ROWNUM = 1
            ),
            500000000 + MOD(ORA_HASH(s.SECURITY_REFERENCE), 4500000000)
        )
    ),
    2
)
WHERE s.SECURITY_FAMILY = 'F'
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


def main():
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CONTEXT_ID])

    cur.execute("SELECT COUNT(*) FROM SECURITY WHERE SECURITY_FAMILY = 'F' AND TOTAL IS NULL")
    null_before = cur.fetchone()[0]
    print(f"Funds with NULL TOTAL (before): {null_before}")

    set_triggers(cur, False)
    try:
        cur.execute(UPDATE_SQL)
        updated = cur.rowcount
        conn.commit()
        print(f"Updated rows: {updated}")
    finally:
        set_triggers(cur, True)

    cur.execute(
        """
        SELECT COUNT(*) FROM SECURITY
        WHERE SECURITY_FAMILY = 'F' AND TOTAL IS NOT NULL AND TOTAL > 0
        """
    )
    with_total = cur.fetchone()[0]
    print(f"Funds with TOTAL > 0 (after): {with_total}")

    cur.execute(
        """
        SELECT ROUND(MIN(TOTAL)/1e6, 2), ROUND(MAX(TOTAL)/1e6, 2), ROUND(AVG(TOTAL)/1e6, 2)
        FROM SECURITY WHERE SECURITY_FAMILY = 'F'
        """
    )
    print(f"TOTAL range (M EUR): min/max/avg = {cur.fetchone()}")

    cur.execute(
        """
        SELECT s.SECURITY_REFERENCE, s.TOTAL, sp.NOMINAL,
               ROUND(s.TOTAL / NULLIF(sp.NOMINAL, 0), 1) AS AUM_TO_HOLDING_RATIO
        FROM SECURITY s
        JOIN SECURITY_POSITIONS sp ON sp.SECURITY_REFERENCE = s.SECURITY_REFERENCE
        WHERE s.SECURITY_FAMILY = 'F' AND ROWNUM <= 5
        ORDER BY s.SECURITY_REFERENCE
        """
    )
    print("\nSamples (TOTAL vs position nominal):")
    for row in cur.fetchall():
        print(row)

    cur.execute(
        """
        SELECT COUNT(*) FROM SECURITY
        WHERE SECURITY_FAMILY = 'F' AND TOTAL IS NULL
        """
    )
    print(f"\nCHK_SECURITY_064 violations (NULL TOTAL): {cur.fetchone()[0]}")

    conn.close()


if __name__ == "__main__":
    main()
