"""Probe FOREX check errors in context 92382."""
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


def main():
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CONTEXT_ID])

    cur.execute(
        """
        SELECT COUNT(*) FROM FOREX
        WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
        """
    )
    total = cur.fetchone()[0]
    cur.execute(
        """
        SELECT COUNT(*) FROM FOREX
        WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
          AND CHECK_ERROR_NUMBER IS NOT NULL
        """
    )
    bad = cur.fetchone()[0]
    print(f"CDC FOREX total={total}, with check errors={bad}")

    cur.execute(
        """
        SELECT CHECK_ERROR_NUMBER, COUNT(*)
        FROM FOREX
        WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
          AND CHECK_ERROR_NUMBER IS NOT NULL
        GROUP BY CHECK_ERROR_NUMBER
        ORDER BY COUNT(*) DESC
        """
    )
    print("\nError distribution:")
    for err, cnt in cur.fetchall():
        cur.execute(
            "SELECT constraint_name, source FROM table_constraints WHERE constraint_id = :id",
            {"id": err},
        )
        row = cur.fetchone()
        name = row[0] if row else "?"
        src = row[1] if row else "?"
        print(f"  {err} ({name}): {cnt} rows")
        print(f"    {src}")

    cur.execute(
        """
        SELECT CONTRACT_REFERENCE, CHECK_ERROR_NUMBER, IS_SPOT,
               DELIVERY_TYPE, DELIVERY_DATE, UNSETTLED,
               PURCHASE_DISCOUNT_CURVE_NAME, SALE_DISCOUNT_CURVE_NAME,
               SALE_CCY, PURCHASE_CCY
        FROM FOREX
        WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
          AND CHECK_ERROR_NUMBER IS NOT NULL
          AND ROWNUM <= 5
        """
    )
    print("\nSample bad rows:")
    for row in cur.fetchall():
        print(row)

    conn.close()


if __name__ == "__main__":
    main()
