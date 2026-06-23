"""Probe ACCOUNT_SET / ACCOUNT_CONTRACT_DEF / ACCOUNT_CONTRAT for Cortex."""
from __future__ import annotations

import json
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")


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


def cols(cur, table: str) -> list[str]:
    cur.execute(
        """
        SELECT column_name, data_type, nullable
        FROM user_tab_columns WHERE table_name = :t
        ORDER BY column_id
        """,
        {"t": table.upper()},
    )
    return cur.fetchall()


def dump_table(cur, table: str, where: str = "", limit: int = 50):
    sql = f"SELECT * FROM {table}"
    if where:
        sql += f" WHERE {where}"
    sql += f" FETCH FIRST {limit} ROWS ONLY"
    try:
        cur.execute(sql)
        desc = [d[0] for d in cur.description]
        rows = cur.fetchall()
        return desc, rows
    except oracledb.Error as e:
        return None, str(e)


def main():
    conn = connect()
    cur = conn.cursor()

    # Find related tables
    cur.execute(
        """
        SELECT table_name FROM user_tables
        WHERE table_name LIKE 'ACCOUNT%'
        ORDER BY table_name
        """
    )
    print("ACCOUNT* tables:")
    for (t,) in cur.fetchall():
        print(f"  {t}")

    for table in (
        "ACCOUNT_SET",
        "ACCOUNT_CONTRACT_DEF",
        "ACCOUNT_CONTRAT",
        "ACCOUNT_CONTRACT",
    ):
        print(f"\n=== {table} columns ===")
        for c in cols(cur, table):
            print(f"  {c[0]} ({c[1]}, null={c[2]})")

    for ctx in (92375, 92382):
        cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [ctx])
        print(f"\n{'='*70}\nCONTEXT {ctx}\n{'='*70}")

        for table in ("ACCOUNT_SET", "ACCOUNT_CONTRACT_DEF", "ACCOUNT_CONTRAT"):
            try:
                cur.execute(f"SELECT COUNT(*) FROM {table}")
                print(f"{table}: {cur.fetchone()[0]} rows")
            except oracledb.Error as e:
                print(f"{table}: {e}")

        desc, rows = dump_table(cur, "ACCOUNT_SET", "account_set_name = 'Cortex'")
        print("\nACCOUNT_SET Cortex:")
        if desc:
            for row in rows:
                print(dict(zip(desc, row)))

        desc, rows = dump_table(
            cur,
            "ACCOUNT_CONTRACT_DEF",
            "account_set_name = 'Cortex'",
            100,
        )
        print(f"\nACCOUNT_CONTRACT_DEF Cortex ({len(rows) if desc else 0} rows):")
        if desc:
            for row in rows:
                print(dict(zip(desc, row)))

        desc, rows = dump_table(
            cur,
            "ACCOUNT_CONTRAT",
            "account_set_name = 'Cortex'",
            100,
        )
        print(f"\nACCOUNT_CONTRAT Cortex ({len(rows) if desc else 0} rows):")
        if desc:
            for row in rows[:30]:
                print(dict(zip(desc, row)))
            if len(rows) > 30:
                print(f"  ... +{len(rows)-30} more")

    conn.close()


if __name__ == "__main__":
    main()
