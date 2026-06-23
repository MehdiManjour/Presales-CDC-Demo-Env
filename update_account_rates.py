"""Update CDC ACCOUNT rows: 50% FIXED with interest rates, 50% FLOATING with curve/tenor."""
from __future__ import annotations

import json
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
CONTEXT_ID = 92382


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
    cur.execute(f"ALTER TABLE ACCOUNT {action} ALL TRIGGERS")


UPDATE_FLOATING = """
UPDATE ACCOUNT
SET
    RATE_TYPE = 'FLOATING',
    CURVE_NAME = 'Courbe_EUR',
    TENOR = CASE MOD(ORA_HASH(ACCOUNT_REFERENCE), 2) WHEN 0 THEN '3M' ELSE '6M' END,
    FIRST_FIXING_DATE = VALUE_DATE,
    INTEREST_RATE = CASE ACCOUNT_TYPE
        WHEN 'DEPOSIGHTAUT' THEN ROUND(2.5 + MOD(ORA_HASH(ACCOUNT_REFERENCE), 20) / 10.0, 4)
        WHEN 'LOANOVERDRAF' THEN ROUND(4.0 + MOD(ORA_HASH(ACCOUNT_REFERENCE), 60) / 10.0, 4)
        WHEN 'MKTFACCTLORO' THEN ROUND(3.5 + MOD(ORA_HASH(ACCOUNT_REFERENCE), 20) / 10.0, 4)
        ELSE 3.0
    END
WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'
  AND MOD(ORA_HASH(ACCOUNT_REFERENCE), 2) = 0
"""

UPDATE_FIXED = """
UPDATE ACCOUNT
SET
    RATE_TYPE = 'FIXED',
    CURVE_NAME = NULL,
    TENOR = NULL,
    FIRST_FIXING_DATE = NULL,
    FIXING_RULE = NULL,
    RESET_FREQUENCY = NULL,
    FIXING_CURRENT_VALUE = NULL,
    MKT_SPREAD = NULL,
    MULT_SPREAD = NULL,
    INTEREST_RATE = CASE ACCOUNT_TYPE
        WHEN 'DEPOSIGHTAUT' THEN ROUND(2.0 + MOD(ORA_HASH(ACCOUNT_REFERENCE), 25) / 10.0, 4)
        WHEN 'LOANOVERDRAF' THEN ROUND(4.0 + MOD(ORA_HASH(ACCOUNT_REFERENCE), 80) / 10.0, 4)
        WHEN 'MKTFACCTLORO' THEN ROUND(3.5 + MOD(ORA_HASH(ACCOUNT_REFERENCE), 25) / 10.0, 4)
        ELSE 3.0
    END
WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'
  AND MOD(ORA_HASH(ACCOUNT_REFERENCE), 2) = 1
"""

VERIFY_SQL = """
SELECT RATE_TYPE, COUNT(*) AS CNT,
       ROUND(MIN(INTEREST_RATE), 4) AS MIN_RATE,
       ROUND(MAX(INTEREST_RATE), 4) AS MAX_RATE,
       SUM(CASE WHEN INTEREST_RATE IS NULL THEN 1 ELSE 0 END) AS NULL_RATES,
       SUM(CASE WHEN RATE_TYPE = 'FIXED' AND (CURVE_NAME IS NOT NULL OR TENOR IS NOT NULL) THEN 1 ELSE 0 END) AS FIXED_BAD,
       SUM(CASE WHEN RATE_TYPE = 'FLOATING' AND (CURVE_NAME IS NULL OR TENOR IS NULL OR FIRST_FIXING_DATE IS NULL) THEN 1 ELSE 0 END) AS FLOAT_BAD
FROM ACCOUNT
WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'
GROUP BY RATE_TYPE
ORDER BY RATE_TYPE
"""

CONSTRAINT_CHECK = """
SELECT COUNT(*) FROM ACCOUNT
WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'
  AND (
    RATE_TYPE NOT IN ('FIXED', 'FLOATING')
    OR (RATE_TYPE = 'FIXED' AND INTEREST_RATE IS NULL)
    OR (RATE_TYPE = 'FIXED' AND (CURVE_NAME IS NOT NULL OR TENOR IS NOT NULL
        OR FIXING_RULE IS NOT NULL OR RESET_FREQUENCY IS NOT NULL
        OR FIRST_FIXING_DATE IS NOT NULL OR FIXING_CURRENT_VALUE IS NOT NULL
        OR MKT_SPREAD IS NOT NULL OR MULT_SPREAD IS NOT NULL))
    OR (RATE_TYPE = 'FLOATING' AND (CURVE_NAME IS NULL OR TENOR IS NULL))
    OR (RATE_TYPE = 'FLOATING' AND FIRST_FIXING_DATE < VALUE_DATE)
    OR CAPITALIZATION_RATE IS NULL
  )
"""


def main():
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CONTEXT_ID])

    cur.execute("SELECT COUNT(*) FROM ACCOUNT WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'")
    total = cur.fetchone()[0]
    print(f"CDC accounts to update: {total}")

    set_triggers(cur, False)
    try:
        cur.execute(UPDATE_FLOATING)
        floating_updated = cur.rowcount
        cur.execute(UPDATE_FIXED)
        fixed_updated = cur.rowcount
        conn.commit()
        print(f"Updated FLOATING: {floating_updated}, FIXED: {fixed_updated}")
    finally:
        set_triggers(cur, True)

    print("\nDistribution after update:")
    for row in cur.execute(VERIFY_SQL):
        print(row)

    cur.execute(CONSTRAINT_CHECK)
    violations = cur.fetchone()[0]
    print(f"\nConstraint violations (basic check): {violations}")

    cur.execute(
        """
        SELECT ACCOUNT_TYPE, RATE_TYPE, COUNT(*),
               ROUND(AVG(INTEREST_RATE), 2) AS AVG_RATE
        FROM ACCOUNT WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'
        GROUP BY ACCOUNT_TYPE, RATE_TYPE
        ORDER BY ACCOUNT_TYPE, RATE_TYPE
        """
    )
    print("\nBy account type:")
    for row in cur.fetchall():
        print(row)

    try:
        cur.callproc("PACK_BATCH.RECHECK_TABLE", ["ACCOUNT", "Y"])
        print("\nPACK_BATCH.RECHECK_TABLE completed")
    except oracledb.Error as exc:
        print(f"\nRECHECK_TABLE skipped: {exc}")

    conn.close()


if __name__ == "__main__":
    main()
