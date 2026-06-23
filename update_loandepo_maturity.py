"""Fix LOANDEPO rows where maturity_date <= value_date using average tenor."""
from __future__ import annotations

import json
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
CONTEXT_ID = 92382

AVG_TENOR_SQL = """
SELECT ROUND(AVG(MATURITY_DATE - VALUE_DATE))
FROM LOANDEPO
WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
  AND MATURITY_DATE > VALUE_DATE
"""

UPDATE_SQL = """
UPDATE LOANDEPO
SET MATURITY_DATE = VALUE_DATE + :avg_days
WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
  AND MATURITY_DATE <= VALUE_DATE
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
    cur.execute(f"ALTER TABLE LOANDEPO {action} ALL TRIGGERS")


def main():
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CONTEXT_ID])

    cur.execute(
        """
        SELECT COUNT(*) FROM LOANDEPO
        WHERE CONTRACT_REFERENCE LIKE 'CDC_%' AND MATURITY_DATE <= VALUE_DATE
        """
    )
    bad_before = cur.fetchone()[0]
    print(f"Rows with maturity_date <= value_date (before): {bad_before}")

    cur.execute(AVG_TENOR_SQL)
    avg_days = int(cur.fetchone()[0])
    print(f"Average tenor (days, valid CDC rows): {avg_days}")

    set_triggers(cur, False)
    try:
        cur.execute(UPDATE_SQL, {"avg_days": avg_days})
        updated = cur.rowcount
        conn.commit()
        print(f"Updated rows: {updated}")
    finally:
        set_triggers(cur, True)

    cur.execute(
        """
        SELECT COUNT(*) FROM LOANDEPO
        WHERE CONTRACT_REFERENCE LIKE 'CDC_%' AND MATURITY_DATE <= VALUE_DATE
        """
    )
    bad_after = cur.fetchone()[0]
    print(f"Rows with maturity_date <= value_date (after): {bad_after}")

    cur.execute(
        """
        SELECT CONTRACT_REFERENCE, VALUE_DATE, MATURITY_DATE,
               MATURITY_DATE - VALUE_DATE AS TENOR_DAYS
        FROM LOANDEPO
        WHERE CONTRACT_REFERENCE IN (
            'CDC_LD_DEP_M_00003996', 'CDC_LD_DEP_M_00003997',
            'CDC_LD_DEP_M_00003998', 'CDC_LD_DEP_M_00003999'
        )
        ORDER BY CONTRACT_REFERENCE
        """
    )
    print("\nUpdated samples:")
    for row in cur.fetchall():
        print(row)

    conn.close()


if __name__ == "__main__":
    main()
